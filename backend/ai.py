"""Checked model decisions and read-only explanations over durable account snapshots."""
import asyncio
import base64
import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from . import ai_provider as provider
from .store import DB, connect
from .strategy import Engine, decimal, money
from .trading import LOCK, RunRequest, create_run, present, save_state

router = APIRouter(prefix='/api/ai')
feed_status = lambda: {'status': 'unavailable'}
MODEL_GATE = asyncio.Lock()


def now_ms():
    return int(time.time() * 1000)


class Decision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    context_id: str = Field(min_length=1, max_length=100)
    action: Literal['buy', 'sell', 'hold']
    reason: str = Field(min_length=1, max_length=1200)


class Question(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=1, max_length=1200)


class ChartQuestion(Question):
    image: str = Field(max_length=4000000)
    symbol: str = Field(pattern=r'^(AAPL|MSFT|BTC-USD)$')
    mode: Literal['live', 'replay']
    captured_ms: int
    fast: int = Field(ge=2, le=199)
    slow: int = Field(ge=3, le=200)
    first_time: int | None = None
    last_time: int | None = None


def cancel_pending(con, row, reason):
    engine = Engine(json.loads(row['config_json']), json.loads(row['state_json']))
    if engine.s['pending'] is not None:
        engine.s['orders'][engine.s['pending']].update(status='cancelled', reason=reason)
        engine.s['pending'] = None
        save_state(con, row['id'], engine)


def initialize_ai(path=DB):
    with LOCK, connect(path) as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS ai_bots (
          run_id TEXT PRIMARY KEY REFERENCES simulation_runs(id), enabled INTEGER NOT NULL DEFAULT 0,
          version INTEGER NOT NULL DEFAULT 0, expires_ms INTEGER NOT NULL DEFAULT 0,
          remaining INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS ai_decisions (
          id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES simulation_runs(id), candle_time INTEGER NOT NULL,
          created_ms INTEGER NOT NULL, completed_ms INTEGER, status TEXT NOT NULL,
          context_json TEXT NOT NULL, response_json TEXT, checks_json TEXT NOT NULL,
          order_id INTEGER, after_json TEXT, UNIQUE(run_id,candle_time));
        CREATE TABLE IF NOT EXISTS ai_interactions (
          id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES simulation_runs(id), kind TEXT NOT NULL,
          created_ms INTEGER NOT NULL, context_json TEXT NOT NULL, question TEXT NOT NULL,
          response_json TEXT NOT NULL, image_sha256 TEXT);
        CREATE TABLE IF NOT EXISTS ai_audio_sessions (
          id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES simulation_runs(id), started_ms INTEGER NOT NULL,
          ended_ms INTEGER, status TEXT NOT NULL, context_json TEXT NOT NULL,
          input_bytes INTEGER NOT NULL DEFAULT 0, output_bytes INTEGER NOT NULL DEFAULT 0, detail TEXT);
        ''')
        # Restart is not consent to resume model calls or fill an old AI order.
        con.execute('UPDATE ai_bots SET enabled=0,version=version+1')
        con.execute("UPDATE ai_decisions SET status='interrupted',completed_ms=?,checks_json=? WHERE status='requesting'",
                    (now_ms(), json.dumps(['Backend restarted before the response was applied'])))
        con.execute("UPDATE ai_audio_sessions SET status='interrupted',ended_ms=? WHERE ended_ms IS NULL", (now_ms(),))
        for row in con.execute('SELECT r.* FROM simulation_runs r JOIN ai_bots b ON b.run_id=r.id').fetchall():
            cancel_pending(con, row, 'AI account paused after backend restart')


def get_row(con, run_id):
    row = con.execute('SELECT * FROM simulation_runs WHERE id=?', (run_id,)).fetchone()
    if row is None:
        raise HTTPException(404, 'Simulation not found')
    return row


def context_for(con, row, timestamp=None):
    timestamp = now_ms() if timestamp is None else timestamp
    run = present(row)
    points = run['points'][-20:]
    last = points[-1] if points else None
    quote = con.execute('SELECT seq,identity,revision,source_ms,received_ms,price FROM observations WHERE symbol=? AND seq<=? ORDER BY seq DESC LIMIT 1',
                        (run['symbol'], run['last_seq'])).fetchone()
    quote = dict(quote) if quote else None
    candidate = last['crossover'] if last else None
    if (not last or last['available_ms'] <= run['created_ms'] or run['pending'] or
        (candidate == 'buy' and decimal(run['totals']['position']) != 0) or
        (candidate == 'sell' and decimal(run['totals']['position']) == 0)):
        candidate = None
    previous = []
    for item in con.execute('SELECT id,status,response_json,order_id,completed_ms FROM ai_decisions WHERE run_id=? AND completed_ms IS NOT NULL ORDER BY created_ms DESC LIMIT 3', (run['id'],)):
        response = json.loads(item['response_json']) if item['response_json'] else None
        previous.append(dict(id=item['id'], status=item['status'], order_id=item['order_id'], completed_ms=item['completed_ms'], model_response=response.get('text') if response else None))
    source = ('Live Yahoo Finance WebSocket observations; older receipts used only for indicator warmup' if run['mode']=='paper' else run['metadata']['source_label'])
    return dict(context_id=str(uuid.uuid4()), captured_ms=timestamp,
                captured_at_utc=datetime.fromtimestamp(timestamp/1000, timezone.utc).isoformat(), simulated=True,
                run_id=run['id'], mode=run['mode'], status=run['status'], symbol=run['symbol'],
                source=source, feed=dict(feed_status()), recent_ai_decisions=previous,
                config=run['config'], receipt_cutoff=run['last_seq'], latest_observation=quote,
                source_age_ms=timestamp-quote['source_ms'] if quote else None,
                receipt_age_ms=timestamp-quote['received_ms'] if quote else None,
                completed_candles=points, totals=run['totals'], pending=run['pending'],
                recent_orders=run['orders'][-5:], recent_fills=run['fills'][-5:],
                candidate_action=candidate or 'hold',
                assumptions=run['metadata']['assumptions'])


def snapshot(run_id, path=DB):
    with LOCK, connect(path) as con:
        return context_for(con, get_row(con, run_id))


def fresh_checks(context, timestamp):
    issues = []
    quote = context['latest_observation']
    if context['feed'].get('status') != 'live':
        issues.append('Yahoo feed is not live')
    if not quote or not (0 <= timestamp-quote['source_ms'] <= 30000 and 0 <= timestamp-quote['received_ms'] <= 30000):
        issues.append('A quote with source and receipt ages under 30 seconds is required')
    points = context['completed_candles']
    if not points or not 0 <= timestamp-(points[-1]['time']+60)*1000 <= 90000:
        issues.append('No recently completed candle')
    elif points[-1]['slow'] is None:
        issues.append('Both SMAs must finish warming up')
    return issues


def decision_view(con, row):
    item = dict(row)
    for key in ('context', 'response', 'checks', 'after'):
        raw = item.pop(key+'_json')
        item[key] = json.loads(raw) if raw else None
    item['order'] = None
    item['fill'] = None
    if item['order_id']:
        order = con.execute('SELECT detail_json FROM simulated_orders WHERE run_id=? AND id=?', (item['run_id'], item['order_id'])).fetchone()
        item['order'] = json.loads(order[0]) if order else None
        fill = con.execute('SELECT detail_json FROM simulated_fills WHERE run_id=? AND order_id=?', (item['run_id'], item['order_id'])).fetchone()
        item['fill'] = json.loads(fill[0]) if fill else None
    return item


async def decide(run_id, path=DB, automatic=False):
    # Serialize provider calls, while keeping database/account locks out of awaits.
    if MODEL_GATE.locked():
        raise HTTPException(409, 'Another model request is in progress')
    async with MODEL_GATE:
        with LOCK, connect(path) as con:
            row = get_row(con, run_id)
            bot = con.execute('SELECT * FROM ai_bots WHERE run_id=?', (run_id,)).fetchone()
            if not bot or row['status'] != 'running':
                raise HTTPException(409, 'Choose a running AI paper account')
            timestamp = now_ms()
            if automatic and (not bot['enabled'] or timestamp >= bot['expires_ms'] or bot['remaining'] <= 0):
                raise HTTPException(409, 'Automation is paused or its limit was reached')
            context = context_for(con, row, timestamp)
            problems = fresh_checks(context, timestamp)
            if problems:
                raise HTTPException(409, '; '.join(problems))
            last = context['completed_candles'][-1]
            existing = con.execute('SELECT * FROM ai_decisions WHERE run_id=? AND candle_time=?', (run_id, last['time'])).fetchone()
            if existing:
                return decision_view(con, existing)
            if not provider.settings()['configured']:
                raise HTTPException(503, 'Configure Gemini in the ignored backend-only .env first')
            decision_id = str(uuid.uuid4())
            version = bot['version']
            con.execute('INSERT INTO ai_decisions VALUES(?,?,?,?,NULL,?,?,NULL,?,NULL,NULL)',
                        (decision_id, run_id, last['time'], timestamp, 'requesting', json.dumps(context), '[]'))
            if automatic:
                con.execute('UPDATE ai_bots SET remaining=remaining-1 WHERE run_id=?', (run_id,))
        response = None
        checks = []
        decision = None
        try:
            response = await provider.generate(provider.DECISION_SYSTEM, json.dumps(context), Decision.model_json_schema())
            decision = Decision.model_validate_json(response['text'])
            if not decision.reason.strip():
                checks.append('Empty explanation')
        except ValidationError:
            checks.append('Model output failed the strict decision schema')
        except provider.ProviderError as exc:
            checks.append(str(exc))
        with LOCK, connect(path) as con:
            row = get_row(con, run_id)
            engine = Engine(json.loads(row['config_json']), json.loads(row['state_json']))
            bot = con.execute('SELECT * FROM ai_bots WHERE run_id=?', (run_id,)).fetchone()
            current = context_for(con, row)
            checks.extend(fresh_checks(current, now_ms()))
            if now_ms()-timestamp > 25000:
                checks.append('Response arrived after its 25-second deadline')
            if row['status'] != 'running' or bot['version'] != version:
                checks.append('Account or automation controls changed while awaiting the model')
            if automatic and (not bot['enabled'] or now_ms() >= bot['expires_ms']):
                checks.append('Automation stopped or expired during the model call')
            if engine.s['last_closed'] != last['time']:
                checks.append('A newer completed candle superseded this decision')
            if current['pending'] or any(current['totals'][k] != context['totals'][k] for k in ('cash', 'position', 'cost_basis')):
                checks.append('Account state changed or an order is already pending')
            if decision:
                if decision.context_id != context['context_id']:
                    checks.append('Response context identity does not match')
                if decision.action != 'hold' and decision.action != context['candidate_action']:
                    checks.append('Model direction did not match the eligible SMA crossover')
                if decision.action == 'buy' and current['latest_observation']:
                    estimated = money(decimal(current['latest_observation']['price']) * decimal(engine.config['quantity']) * (1+decimal(engine.config['slippage_bps'])/10000)) + money(engine.config['fee'])
                    if estimated > decimal(engine.s['cash']):
                        checks.append('Insufficient simulated cash including fee and slippage')
            order_id = None
            status = 'rejected' if checks or not decision else 'held'
            if not checks and decision and decision.action != 'hold':
                # Quotes received DURING inference are already known; none may fill
                # the newly approved order. Freeze its cursor at application time.
                engine.signal(decision.action, dict(last, available_ms=now_ms(), as_of_seq=engine.s['last_seq']))
                order_id = engine.s['orders'][-1]['id']
                engine.s['orders'][-1]['ai_decision_id'] = decision_id
                engine.s['orders'][-1]['expires_ms'] = now_ms()+30000
                save_state(con, run_id, engine)
                status = 'queued'
            if not checks:
                checks = ['Schema and context matched; fresh feed and closed candle; unchanged account; SMA gate passed',
                          'Hold: no order requested' if status == 'held' else 'Order queued; only a later fresh quote can fill']
            con.execute('UPDATE ai_decisions SET completed_ms=?,status=?,response_json=?,checks_json=?,order_id=?,after_json=? WHERE id=?',
                        (now_ms(), status, json.dumps(response) if response else None, json.dumps(checks), order_id, json.dumps(engine.totals()), decision_id))
            return decision_view(con, con.execute('SELECT * FROM ai_decisions WHERE id=?', (decision_id,)).fetchone())


@router.get('/status')
def status():
    return dict(**provider.settings(), automatic_limit='10 model calls / 10 minutes per start', voice_limit_seconds=120)


@router.post('/accounts')
def new_account(request: RunRequest):
    if request.mode != 'paper' or request.source != 'yahoo':
        raise HTTPException(422, 'AI accounts require paper mode and Yahoo observations')
    with LOCK:
        run = create_run(request, controller='ai')
        with connect() as con:
            con.execute('INSERT INTO ai_bots(run_id) VALUES(?)', (run['id'],))
    return run


@router.get('/accounts/{run_id}')
def account(run_id: str):
    with LOCK, connect() as con:
        row = get_row(con, run_id)
        bot = con.execute('SELECT * FROM ai_bots WHERE run_id=?', (run_id,)).fetchone()
        decisions = con.execute('SELECT * FROM ai_decisions WHERE run_id=? ORDER BY created_ms DESC LIMIT 20', (run_id,)).fetchall()
        return dict(run=present(row), bot=dict(bot) if bot else None, decisions=[decision_view(con, d) for d in decisions])


@router.get('/context/{run_id}')
def context_route(run_id: str):
    return snapshot(run_id)


@router.post('/accounts/{run_id}/{action}')
def control(run_id: str, action: str):
    if action not in ('start', 'pause'):
        raise HTTPException(404, 'Unknown AI control')
    with LOCK, connect() as con:
        row = get_row(con, run_id)
        bot = con.execute('SELECT * FROM ai_bots WHERE run_id=?', (run_id,)).fetchone()
        if not bot or row['status'] != 'running':
            raise HTTPException(409, 'Choose a running AI account')
        if action == 'start' and not provider.settings()['configured']:
            raise HTTPException(503, 'Configure Gemini first')
        con.execute('UPDATE ai_bots SET enabled=?,version=version+1,expires_ms=?,remaining=10 WHERE run_id=?',
                    (int(action=='start'), now_ms()+600000, run_id))
        if action == 'pause':
            cancel_pending(con, row, 'Automation paused before order filled')
    return {'enabled': action == 'start'}


@router.post('/decisions/{run_id}')
async def decision_route(run_id: str):
    return await decide(run_id)


async def explain(run_id, request, kind, path=DB):
    context = snapshot(run_id, path)
    image_data = None
    image_hash = None
    payload = {'snapshot': context, 'question': request.question}
    if kind == 'vision':
        prefix = 'data:image/png;base64,'
        if not request.image.startswith(prefix):
            raise HTTPException(422, 'Capture a PNG chart first')
        image_data = request.image[len(prefix):]
        try:
            raw = base64.b64decode(image_data, validate=True)
        except (ValueError, base64.binascii.Error):
            raise HTTPException(422, 'Invalid chart image') from None
        if not raw.startswith(b'\x89PNG\r\n\x1a\n') or not 32 <= len(raw) <= 3000000:
            raise HTTPException(422, 'Chart PNG must be under 3 MB')
        if not 0 <= now_ms()-request.captured_ms <= 120000:
            raise HTTPException(422, 'Chart capture expired; capture it again')
        image_hash = hashlib.sha256(raw).hexdigest()
        payload['chart'] = request.model_dump(exclude={'image', 'question'})
        payload['instruction'] = 'Inspect the actual image. Describe candles, colored SMAs and any visible crossover. Disclose image uncertainty, chart/account symbol or time mismatches, and provisional/revised chart vs frozen decision values. Do not infer precise figures from pixels.'
        context['chart_capture'] = dict(payload['chart'], sha256=image_hash)
    else:
        with connect(path) as con:
            rows = con.execute("SELECT question,response_json FROM ai_interactions WHERE run_id=? AND kind='chat' ORDER BY created_ms DESC LIMIT 3", (run_id,)).fetchall()
        payload['conversation'] = [{'question': r['question'], 'answer': json.loads(r['response_json']).get('text', '')[:3000]} for r in reversed(rows)]
    if MODEL_GATE.locked():
        raise HTTPException(409, 'Another model request is in progress')
    async with MODEL_GATE:
        try:
            response = await provider.generate(provider.EXPLAIN_SYSTEM, json.dumps(payload), image=image_data)
        except provider.ProviderError as exc:
            raise HTTPException(503, str(exc)) from None
    interaction_id = str(uuid.uuid4())
    with connect(path) as con:
        con.execute('INSERT INTO ai_interactions VALUES(?,?,?,?,?,?,?,?)',
                    (interaction_id, run_id, kind, now_ms(), json.dumps(context), request.question, json.dumps(response), image_hash))
    return dict(id=interaction_id, kind=kind, context=context, **response)


@router.post('/chat/{run_id}')
async def chat_route(run_id: str, request: Question):
    return await explain(run_id, request, 'chat')


@router.post('/vision/{run_id}')
async def vision_route(run_id: str, request: ChartQuestion):
    return await explain(run_id, request, 'vision')


async def bot_worker():
    while True:
        with LOCK, connect() as con:
            con.execute('UPDATE ai_bots SET enabled=0 WHERE expires_ms<=? OR remaining<=0', (now_ms(),))
            bots = con.execute("SELECT b.run_id FROM ai_bots b JOIN simulation_runs r ON r.id=b.run_id WHERE b.enabled=1 AND r.status='running'").fetchall()
        for bot in bots:
            try:
                await decide(bot['run_id'], automatic=True)
            except HTTPException:
                pass  # Freshness/warmup/busy are expected waits; no provider fallback.
        await asyncio.sleep(2)

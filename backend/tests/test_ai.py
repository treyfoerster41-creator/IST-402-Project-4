"""Deterministic mocked-provider checks. These do not establish live Gemini success."""
import asyncio
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from backend import ai
from backend.ai_provider import ProviderError, generate_sync
from backend.live_audio import audio_input, output_events, relay
from backend.store import initialize, ingest, connect
from backend.strategy import Engine
from backend.trading import RunRequest, initialize_trading, save_state, update_accounts


class DecisionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'test.db'
        initialize(self.path); initialize_trading(self.path); ai.initialize_ai(self.path)
        self.start = 1800000000000
        self.now = self.start+301000
        self.config = RunRequest(mode='paper', fast=2, slow=3).model_dump() | {'controller':'ai'}
        engine = Engine(self.config)
        for i, price in enumerate([100,99,98,99,103,104]):
            timestamp = self.start+i*60000
            ingest({'id':'AAPL','time':timestamp,'price':price,'day_volume':100+i}, self.path, received_ms=timestamp+1000)
        with connect(self.path) as con:
            for row in con.execute('SELECT * FROM observations ORDER BY seq'):
                engine.quote(dict(row))
            con.execute('INSERT INTO simulation_runs VALUES(?,?,?,?,?,?,?,?,?)',
                        ('test','paper','running','AAPL','yahoo',self.start+122000,json.dumps(self.config),
                         json.dumps({'source_label':'SYNTHETIC test observations','assumptions':'Test only'}),json.dumps(engine.s)))
            con.execute("INSERT INTO ai_bots(run_id) VALUES('test')")
        self.assertEqual(engine.s['points'][-1]['crossover'], 'buy')
        self.assertEqual(engine.s['orders'], [])
        self.patches = [patch.object(ai, 'now_ms', lambda:self.now), patch.object(ai, 'feed_status', lambda:{'status':'live'}),
                        patch.object(ai.provider, 'settings', lambda:{'configured':True}), patch.object(ai, 'MODEL_GATE', asyncio.Lock())]
        for p in self.patches: p.start()

    def tearDown(self):
        for p in reversed(self.patches): p.stop()
        self.tmp.cleanup()

    async def answer(self, system, text, schema=None, **kwargs):
        context = json.loads(text)
        return {'model':'MOCK','text':json.dumps({'context_id':context['context_id'],'action':'buy','reason':'Synthetic crossover approved for this test.'})}

    def engine(self):
        with connect(self.path) as con:
            return Engine(self.config, json.loads(con.execute("SELECT state_json FROM simulation_runs WHERE id='test'").fetchone()[0]))

    async def test_checked_decision_later_fill_and_duplicate_idempotency(self):
        with patch.object(ai.provider, 'generate', side_effect=self.answer) as model:
            result = await ai.decide('test', self.path)
            same = await ai.decide('test', self.path)
        self.assertEqual(result['status'], 'queued')
        self.assertEqual(result['id'], same['id'])
        self.assertEqual(model.call_count, 1)
        self.assertEqual(self.engine().s['fills'], [])
        timestamp = self.now+500
        ingest({'id':'AAPL','time':timestamp,'price':105,'day_volume':110},self.path,received_ms=timestamp+100)
        update_accounts(self.path, now_ms=timestamp+100)
        e = self.engine()
        self.assertEqual(len(e.s['fills']), 1)
        self.assertEqual(e.s['fills'][0]['receipt_seq'], 7)
        self.assertEqual(e.totals()['cash'], '9893.95')
        self.assertEqual(float(e.totals()['position']), 1)
        update_accounts(self.path, now_ms=timestamp+100)
        self.assertEqual(len(self.engine().s['fills']), 1)

    async def test_bad_schema_extra_fields_wrong_identity_direction_and_blank_reason(self):
        variants = ['not json', {'action':'buy','context_id':'wrong','reason':'x'},
                    {'action':'sell','reason':'x'}, {'action':'buy','reason':'x','quantity':99},
                    {'action':'BUY','reason':'x'}, {'action':'buy','reason':'   '}]
        for variant in variants:
            with self.subTest(variant=variant):
                with connect(self.path) as con: con.execute('DELETE FROM ai_decisions')
                async def invalid(system, text, schema):
                    obj = variant
                    if isinstance(obj, dict): obj = {'context_id':json.loads(text)['context_id'], **obj}
                    return {'model':'MOCK','text':json.dumps(obj) if isinstance(obj,dict) else obj}
                with patch.object(ai.provider, 'generate', side_effect=invalid): result = await ai.decide('test', self.path)
                self.assertEqual(result['status'], 'rejected')
                self.assertEqual(self.engine().s['orders'], [])

    async def test_hold_records_explanation_without_order(self):
        async def hold(*args, **kwargs):
            value = await self.answer(*args, **kwargs)
            obj = json.loads(value['text']); obj['action'] = 'hold'; value['text'] = json.dumps(obj)
            return value
        with patch.object(ai.provider, 'generate', side_effect=hold): result = await ai.decide('test', self.path)
        self.assertEqual(result['status'], 'held'); self.assertEqual(self.engine().s['orders'], [])

    async def test_provider_unavailable_is_durable_and_never_trades(self):
        with patch.object(ai.provider, 'generate', side_effect=ProviderError('Mock service unavailable')):
            result = await ai.decide('test', self.path)
        self.assertEqual(result['status'], 'rejected')
        self.assertIn('Mock service unavailable', result['checks'])
        self.assertIsNone(result['response']); self.assertEqual(self.engine().s['orders'], [])

    async def test_stale_or_unavailable_feed_never_calls_model(self):
        for status, offset in [('unavailable',0),('live',31000)]:
            with self.subTest(status=status,offset=offset), patch.object(ai, 'feed_status', lambda:{'status':status}), patch.object(ai.provider, 'generate') as model:
                self.now += offset
                with self.assertRaises(HTTPException) as exc: await ai.decide('test', self.path)
                self.assertEqual(exc.exception.status_code,409)
                model.assert_not_called()

    async def test_stop_or_new_candle_during_inference_rejects_response(self):
        async def change(system,text,schema):
            with connect(self.path) as con:
                con.execute("UPDATE ai_bots SET version=version+1 WHERE run_id='test'")
            return await self.answer(system,text,schema)
        with patch.object(ai.provider, 'generate', side_effect=change): result = await ai.decide('test',self.path)
        self.assertEqual(result['status'],'rejected'); self.assertEqual(self.engine().s['orders'],[])

    async def test_quotes_during_inference_cannot_fill_approved_order(self):
        async def during(system,text,schema):
            timestamp=self.now+100
            ingest({'id':'AAPL','time':timestamp,'price':104,'day_volume':120},self.path,received_ms=timestamp+100)
            update_accounts(self.path,now_ms=timestamp+100)
            self.now+=200
            return await self.answer(system,text,schema)
        with patch.object(ai.provider,'generate',side_effect=during): result=await ai.decide('test',self.path)
        self.assertEqual(result['status'],'queued')
        self.assertEqual(result['order']['decision_seq'],7)
        self.assertEqual(self.engine().s['fills'],[])

    async def test_ai_order_expiry_and_restart_preserve_account(self):
        with patch.object(ai.provider,'generate',side_effect=self.answer): await ai.decide('test',self.path)
        update_accounts(self.path,now_ms=self.now+31000)
        self.assertEqual(self.engine().s['orders'][0]['status'],'cancelled')
        ai.initialize_ai(self.path)
        self.assertEqual(self.engine().s['orders'][0]['status'],'cancelled')
        self.assertEqual(self.engine().s['cash'],'10000.00')
        with connect(self.path) as con: self.assertEqual(con.execute('SELECT enabled FROM ai_bots').fetchone()[0],0)

    async def test_insufficient_cash_rejected_before_order(self):
        e=self.engine();e.s['cash']='1.00'
        with connect(self.path) as con: save_state(con,'test',e)
        with patch.object(ai.provider,'generate',side_effect=self.answer): result=await ai.decide('test',self.path)
        self.assertEqual(result['status'],'rejected');self.assertIn('Insufficient', ' '.join(result['checks']))
        self.assertEqual(self.engine().s['orders'],[])

    async def test_new_closed_candle_and_late_response_are_rejected(self):
        async def late(system,text,schema):
            self.now += 26000
            return await self.answer(system,text,schema)
        with patch.object(ai.provider,'generate',side_effect=late): result=await ai.decide('test',self.path)
        self.assertEqual(result['status'],'rejected')
        self.assertIn('25-second deadline',' '.join(result['checks']))
        self.now -= 26000
        with connect(self.path) as con: con.execute('DELETE FROM ai_decisions')
        async def newer(system,text,schema):
            e=self.engine(); e.s['last_closed']+=60
            with connect(self.path) as con: save_state(con,'test',e)
            return await self.answer(system,text,schema)
        with patch.object(ai.provider,'generate',side_effect=newer): result=await ai.decide('test',self.path)
        self.assertEqual(result['status'],'rejected')
        self.assertIn('newer completed candle',' '.join(result['checks']))
        self.assertEqual(self.engine().s['orders'],[])

    async def test_checked_sell_closes_position_and_realizes_pnl(self):
        e=self.engine();e.s.update(cash='9900.00',position='1',cost_basis='100.00')
        e.s['points'][-1]['crossover']='sell'
        with connect(self.path) as con: save_state(con,'test',e)
        async def sell(*args,**kwargs):
            value=await self.answer(*args,**kwargs)
            obj=json.loads(value['text']);obj['action']='sell';value['text']=json.dumps(obj)
            return value
        with patch.object(ai.provider,'generate',side_effect=sell): result=await ai.decide('test',self.path)
        self.assertEqual(result['status'],'queued')
        timestamp=self.now+500
        ingest({'id':'AAPL','time':timestamp,'price':105,'day_volume':110},self.path,received_ms=timestamp+100)
        update_accounts(self.path,now_ms=timestamp+100)
        totals=self.engine().totals()
        self.assertEqual(totals['position'],'0')
        self.assertEqual(totals['realized'],'3.95')
        self.assertEqual(totals['cash'],'10003.95')

    async def test_no_crossover_or_warmup_trade_cannot_be_invented_by_model(self):
        e=self.engine();e.s['points'][-1]['crossover']=None
        with connect(self.path) as con: save_state(con,'test',e)
        with patch.object(ai.provider,'generate',side_effect=self.answer): result=await ai.decide('test',self.path)
        self.assertEqual(result['context']['candidate_action'],'hold')
        self.assertEqual(result['status'],'rejected');self.assertEqual(self.engine().s['orders'],[])

    async def test_chat_and_vision_send_real_context_but_never_trade(self):
        response={'model':'MOCK','text':'This synthetic account has no fills.'}
        with patch.object(ai.provider,'generate',return_value=response) as model:
            chat=await ai.explain('test',ai.Question(question='Explain the position'), 'chat',self.path)
        payload=json.loads(model.call_args.args[1])
        self.assertEqual(payload['snapshot']['totals']['cash'],'10000.00')
        self.assertEqual(chat['model'],'MOCK')
        # Fixed valid 1x1 PNG; a chart image is supplied by real browser capture tests.
        png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a9sAAAAASUVORK5CYII='
        request=ai.ChartQuestion(question='Explain chart',image='data:image/png;base64,'+png,symbol='MSFT',mode='replay',captured_ms=self.now,fast=2,slow=3)
        with patch.object(ai.provider,'generate',return_value=response) as model:
            vision=await ai.explain('test',request,'vision',self.path)
        self.assertEqual(model.call_args.kwargs['image'],png)
        self.assertEqual(vision['context']['chart_capture']['symbol'],'MSFT')
        self.assertEqual(self.engine().s['orders'],[])
        request.image='data:image/png;base64,NOTPNG'
        with self.assertRaises(HTTPException): await ai.explain('test',request,'vision',self.path)

    async def test_automatic_budget_and_concurrency_guard(self):
        with self.assertRaises(HTTPException): await ai.decide('test',self.path,automatic=True)
        await ai.MODEL_GATE.acquire()
        try:
            with self.assertRaises(HTTPException): await ai.decide('test',self.path)
        finally: ai.MODEL_GATE.release()


class AudioTests(unittest.IsolatedAsyncioTestCase):
    def test_pcm_validation_end_and_invalid_messages(self):
        message,count=audio_input({'type':'audio','data':base64.b64encode(b'\x00\x01'*1600).decode()})
        self.assertEqual(count,3200);self.assertEqual(message['realtimeInput']['audio']['mimeType'],'audio/pcm;rate=16000')
        self.assertEqual(audio_input({'type':'end'})[0],{'realtimeInput':{'audioStreamEnd':True}})
        for obj in ([],{}, {'type':'audio','data':'!!!'}, {'type':'audio','data':'AA=='}, {'type':'text','data':'trade'}, {'type':'audio','data':'AAAA','extra':True}):
            with self.subTest(obj=obj),self.assertRaises(ValueError): audio_input(obj)

    def test_all_audio_parts_transcripts_and_interruptions_are_relayed(self):
        blob={'inlineData':{'mimeType':'audio/pcm;rate=24000','data':'AAA='}}
        events=output_events({'serverContent':{'interrupted':True,'modelTurn':{'parts':[blob,blob]},'inputTranscription':{'text':'question'},'outputTranscription':{'text':'answer'},'turnComplete':True}})
        self.assertEqual([e['type'] for e in events],['interrupted','audio','audio','transcript','transcript','turn_complete'])
        with self.assertRaises(ProviderError): output_events({'goAway':{}})

    async def test_provider_disconnect_terminates_waiting_microphone_task(self):
        class Browser:
            cancelled=False
            async def receive_text(self):
                try: await asyncio.Event().wait()
                finally: self.cancelled=True
            async def send_json(self,value): pass
        class Upstream:
            async def __aiter__(self):
                if False: yield None
        browser=Browser()
        with self.assertRaises(ProviderError): await asyncio.wait_for(relay(browser,Upstream(),{'input':0,'output':0}),1)
        self.assertTrue(browser.cancelled)


class ProviderTests(unittest.TestCase):
    def test_http_failure_is_sanitized_and_key_is_in_header(self):
        with patch('backend.ai_provider.credentials',return_value='TEST-SECRET'), patch('backend.ai_provider.requests.post') as post:
            post.return_value.status_code=429
            post.return_value.text='sensitive upstream debug details TEST-SECRET'
            with self.assertRaises(ProviderError) as error: generate_sync('system','question')
            self.assertNotIn('TEST-SECRET',str(error.exception))
            self.assertNotIn('TEST-SECRET',post.call_args.args[0])
            self.assertEqual(post.call_args.kwargs['headers']['x-goog-api-key'],'TEST-SECRET')

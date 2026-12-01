"""Local microphone/PCM relay to Gemini Live; the API key stays on the server."""
import asyncio
import base64
import contextlib
import json
import re
import ssl
import time
import uuid
import certifi
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from websockets.asyncio.client import connect as ws_connect
from . import ai_provider as provider
from .ai import now_ms, snapshot
from .store import connect

router = APIRouter(prefix='/api/ai')
LIVE_URL = 'wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent'
AUDIO_GATE = asyncio.Lock()
ALLOWED_ORIGINS = {f'http://{host}:{port}' for host in ('127.0.0.1', 'localhost') for port in (5174, 5175, 8004, 8005)}


def audio_input(message):
    if not isinstance(message, dict):
        raise ValueError('Invalid audio message')
    if message == {'type': 'end'}:
        return {'realtimeInput': {'audioStreamEnd': True}}, 0
    if set(message) != {'type', 'data'} or message['type'] != 'audio' or not isinstance(message['data'], str) or len(message['data']) > 22000:
        raise ValueError('Invalid audio message')
    try:
        raw = base64.b64decode(message['data'], validate=True)
    except (ValueError, base64.binascii.Error):
        raise ValueError('Invalid PCM encoding') from None
    if not raw or len(raw) % 2 or len(raw) > 16000:
        raise ValueError('Invalid PCM frame size')
    return {'realtimeInput': {'audio': {'data': message['data'], 'mimeType': 'audio/pcm;rate=16000'}}}, len(raw)


def output_events(message):
    if 'error' in message or 'goAway' in message:
        raise provider.ProviderError('Live audio service ended the session. Reconnect to try again.')
    content = message.get('serverContent', {})
    events = []
    if content.get('interrupted'):
        events.append({'type': 'interrupted'})
    for part in content.get('modelTurn', {}).get('parts', []):
        blob = part.get('inlineData', {})
        if blob.get('mimeType', '').startswith('audio/pcm') and blob.get('data'):
            if len(blob['data']) > 2000000:
                raise provider.ProviderError('Oversized live audio response')
            events.append({'type': 'audio', 'data': blob['data'], 'sample_rate': 24000})
    for key, role in (('inputTranscription', 'you'), ('outputTranscription', 'model')):
        text = content.get(key, {}).get('text')
        if text:
            events.append({'type': 'transcript', 'role': role, 'text': text[:4000]})
    if content.get('turnComplete'):
        events.append({'type': 'turn_complete'})
    return events


async def relay(browser, upstream, stats):
    async def from_browser():
        started = time.monotonic()
        while True:
            text = await browser.receive_text()
            if len(text) > 23000:
                raise ValueError('Oversized audio packet')
            message, count = audio_input(json.loads(text))
            stats['input'] += count
            if stats['input'] > (time.monotonic()-started+2)*36000:
                raise ValueError('Audio sent faster than real time')
            await upstream.send(json.dumps(message))

    async def from_provider():
        async for raw in upstream:
            message = json.loads(raw)
            for event in output_events(message):
                if event['type'] == 'audio':
                    stats['output'] += len(base64.b64decode(event['data'], validate=True))
                    if stats['output'] > 24000*2*180:
                        raise provider.ProviderError('Audio output limit reached')
                await browser.send_json(event)
        raise provider.ProviderError('Live audio connection closed. Reconnect to try again.')

    tasks = [asyncio.create_task(from_browser()), asyncio.create_task(from_provider())]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@router.websocket('/audio/{run_id}')
async def audio_session(browser: WebSocket, run_id: str):
    if browser.headers.get('origin') not in ALLOWED_ORIGINS:
        await browser.close(code=1008)
        return
    await browser.accept()
    session_id = None
    stats = {'input': 0, 'output': 0}
    status, detail = 'ended', 'Client ended the session'
    try:
        if AUDIO_GATE.locked():
            raise provider.ProviderError('Another voice session is open. End it first.')
        async with AUDIO_GATE:
            key = provider.credentials()
            context = snapshot(run_id)
            model = provider.settings()['live_model']
            if not re.fullmatch(r'[A-Za-z0-9._-]+', model):
                raise provider.ProviderError('Invalid live model configuration')
            session_id = str(uuid.uuid4())
            with connect() as con:
                con.execute('INSERT INTO ai_audio_sessions(id,run_id,started_ms,status,context_json) VALUES(?,?,?,?,?)',
                            (session_id, run_id, now_ms(), 'connecting', json.dumps(context)))
            setup = {'setup': {'model': 'models/'+model, 'generationConfig': {'responseModalities': ['AUDIO']},
                              'systemInstruction': {'parts': [{'text': provider.EXPLAIN_SYSTEM + '\nThis snapshot is fixed at session start. Say its time when discussing current values. Keep spoken answers under 3 sentences.\n' + json.dumps(context)}]},
                              'inputAudioTranscription': {}, 'outputAudioTranscription': {}}}
            async with ws_connect(LIVE_URL, additional_headers={'x-goog-api-key': key},
                                  ssl=ssl.create_default_context(cafile=certifi.where()),
                                  open_timeout=10, close_timeout=2, max_size=3000000) as upstream:
                await upstream.send(json.dumps(setup))
                async with asyncio.timeout(15):
                    while True:
                        message = json.loads(await upstream.recv())
                        if 'setupComplete' in message:
                            break
                        if 'error' in message:
                            raise provider.ProviderError('Gemini rejected the audio session setup')
                with connect() as con:
                    con.execute("UPDATE ai_audio_sessions SET status='connected' WHERE id=?", (session_id,))
                await browser.send_json({'type': 'ready', 'session_id': session_id, 'model': model,
                                         'captured_ms': context['captured_ms'], 'symbol': context['symbol'], 'limit_seconds': 120})
                await asyncio.wait_for(relay(browser, upstream, stats), 120)
    except WebSocketDisconnect:
        pass
    except asyncio.TimeoutError:
        status, detail = 'ended', 'Audio connection timed out or reached its two-minute limit. Reconnect to continue.'
        with contextlib.suppress(Exception):
            await browser.send_json({'type': 'error', 'message': detail})
    except (provider.ProviderError, HTTPException, ValueError) as exc:
        status = 'failed'
        detail = str(exc) if isinstance(exc, provider.ProviderError) else 'Audio session rejected: invalid context or audio message.'
        with contextlib.suppress(Exception):
            await browser.send_json({'type': 'error', 'message': detail})
    except Exception:
        status, detail = 'failed', 'Live audio service is unavailable. Check the backend configuration and reconnect.'
        with contextlib.suppress(Exception):
            await browser.send_json({'type': 'error', 'message': detail})
    finally:
        if session_id:
            with connect() as con:
                con.execute('UPDATE ai_audio_sessions SET ended_ms=?,status=?,input_bytes=?,output_bytes=?,detail=? WHERE id=?',
                            (now_ms(), status, stats['input'], stats['output'], detail, session_id))
        with contextlib.suppress(Exception):
            await browser.close()

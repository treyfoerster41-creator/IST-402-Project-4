# Part 4.3 — AI decisions, interaction, and live audio

I extended the existing Vue/FastAPI/SQLite application. I kept the Part 4.2 SMA accounts and backtests and added a separate AI-controlled paper account. There is no broker integration.

## Decision and execution flow

```mermaid
flowchart LR
  Y[Yahoo WebSocket] --> O[SQLite observation journal]
  O --> E[Receipt-time engine: closed candles and SMAs]
  E --> C[Bounded account snapshot]
  C --> G[Gemini structured decision]
  G --> V[Backend validation and recheck]
  V -->|eligible approval| Q[Pending simulated order]
  O -->|later fresh receipt| Q
  Q --> F[Fill and Decimal accounting]
  F --> D[SQLite ledger and Vue account display]
  V -->|hold or rejected| D
```

`backend/ai.py` owns the API, context, checks and bot worker. `backend/ai_provider.py` calls Gemini REST through the existing requests package. `backend/strategy.py` continues to own accounting. `backend/live_audio.py` owns the live audio relay. Vue captures the chart, renders answers and sends microphone frames; it does not decide whether an order is allowed.

`POST /api/ai/accounts` creates a Yahoo paper account with `controller=ai`. The same strategy settings are used: fast/slow lengths, starting cash, units, fee and slippage. Existing receipts warm up indicators without placing historical orders. The automatic SMA order path is disabled for this account, but its candle calculations, quote processing, pending-order fills and accounting remain active. Other accounts keep `controller=sma`.

The newest completed candle supplies the candidate. An upward crossover can propose buy while flat; a downward crossover can propose sell while holding. A warmup candle, no crossover, an ineligible position, or a pending order produces hold. Gemini may approve the candidate or hold. A model-generated direction that does not match the candidate is rejected. A decision does not establish that the trade is profitable.

## Context and response

Every snapshot has a UUID, capture timestamp, readable UTC time, run ID, symbol, source/mode, feed state, latest observation identity/revision/source/receipt times and receipt cutoff. It includes up to 20 frozen completed candles with both SMAs, the fixed execution settings, account totals, five recent orders/fills and three recent checked AI responses. No key, database path, unrelated accounts or entire observation journal is sent.

The requested response is exactly `{context_id, action, reason}`. Action is buy, sell or hold; explanation is bounded to 1,200 characters. Pydantic rejects unknown fields, wrong types, missing fields, malformed JSON and unsupported actions. No model quantity, code, SQL, URL or tool call is executed. The provider, returned model version, response text and token usage are recorded with the decision.

Before calling the model, I require a live feed, source and receipt ages from 0 to 30 seconds, a candle closed within 90 seconds, and two warmed-up SMAs. After inference, the backend rechecks those conditions, the 25-second response deadline, context UUID, running account, unchanged cash/position/basis, absence of another pending order, newest closed candle and control version. A pause/stop during inference invalidates the response. Buy affordability is checked using the current quote, fee and slippage; the fill engine checks it again at execution.

SQLite enforces one decision per `(run_id, candle_time)`, including held/rejected decisions. A repeated button click returns the existing record rather than paying for another call or duplicating an order. One in-flight REST model request is allowed per server; database/account locks are released during the network wait. A crash during a request leaves an interrupted record after restart and never retries that candle invisibly.

An approved order freezes the account receipt cursor **after** inference. Quotes processed while the model was thinking cannot fill it. A fill requires a later receipt and a source timestamp at or after approval, with at most 30 seconds of source-to-receipt delay. The order expires after 30 seconds; the original next-minute restriction, fee/slippage calculation and no-short/no-leverage rules still apply. No artificial fill is made during an outage. The price can still differ from the quote the model saw.

Automation starts only when clicked. Each start permits up to 10 model calls over 10 minutes; the worker checks the latest completed candle every two seconds. A manual review can also authorize a simulated order. Pause cancels pending AI orders, increments the control version and preserves filled positions; their marks still update. Restart pauses automation and cancels pending AI orders. Stop paper account freezes the whole account using the existing Part 4.2 control.

## Text, vision and speech

| Capability | Context and transport | What it can do |
|---|---|---|
| Chat | Fresh account snapshot plus up to three previous exchanges; backend REST to Gemini | Explain cash, position, performance, checked decisions and trade history. No trading tools. |
| Vision | Actual Lightweight Charts PNG plus capture time, symbol, mode, visible range, SMA lengths and account snapshot; backend REST to a vision-language model | Interpret candles and SMA appearance, acknowledging pixel uncertainty and mismatched symbols/times. The upper chart can contain provisional/revised values; strategy inputs stay frozen. |
| Live audio | Microphone PCM and a fixed account snapshot; browser WebSocket → FastAPI → Gemini Live WebSocket → streamed audio/transcripts | Two-way spoken explanation of that snapshot. Reconnect refreshes context. No trading tools. |

Chart capture is limited to 3 MB of PNG data and must be no more than two minutes old. The image goes to Gemini; only its SHA-256, capture metadata and interpretation are stored in SQLite. The preview shows the image actually sent. Provider text is rendered through Vue text interpolation with limited bold formatting, never injected as HTML.

The AudioWorklet converts microphone samples to mono signed little-endian PCM16 at 16 kHz in 100 ms frames. Returned PCM16 plays at 24 kHz. Browser echo cancellation is requested. Provider interruption events clear queued playback. Stop, permission denial, disconnect, setup timeout and session errors close the socket, audio context and microphone tracks. One voice session is allowed at a time, with a two-minute limit and bounded message sizes/rate. Only the local application origins are accepted. The backend uses a verified TLS connection and an API-key header; the browser never receives the credential. Sessions do not automatically reconnect and restart microphone capture.

The application records audio-session context, timing, status and byte counts, not microphone audio or transcripts. The separately saved verification WAV is Gemini's response to a synthetic test utterance, not a recording of my microphone. Live provider availability and my device microphone/speaker behavior are separate evidence.

## SQLite additions

All tables are created additively at startup. Existing market and simulation records remain in place.

| Table | Important fields / purpose |
|---|---|
| `ai_bots` | `run_id` primary key, `enabled`, `version`, `expires_ms`, `remaining`; persistent explicit-start controls and budget. |
| `ai_decisions` | UUID primary key, run/candle unique pair, created/completed times, status, frozen context JSON, provider response JSON, checks JSON, order ID, account-after-check JSON. Order/fill status is read from the existing ledger for display. |
| `ai_interactions` | UUID, run, chat/vision kind, time, context, question, provider response, optional image hash. |
| `ai_audio_sessions` | UUID, run, start/end times, status, fixed context, input/output byte counts, sanitized detail. |
| Existing simulation tables | Config now includes `controller`; AI orders include decision UUID and expiry. The original order/fill ledger is reused. |

`GET /api/ai/status` exposes model names and configured/not-configured only. The other routes are account creation/detail/start/pause, context, decision, chat, vision, and `/api/ai/audio/{run_id}` WebSocket. These are unauthenticated localhost classroom endpoints. They are not ready for public hosting or multiple backend workers.

## Models, setup and limits

Defaults verified December 1, 2026: `gemini-3.5-flash-lite` for decisions/chat/vision and `gemini-3.8-live` for audio. Models are backend environment settings. I approved reusing the existing Assignment 3 Gemini key; it was copied locally into the ignored root `.env`, without displaying or committing it. Provider calls may consume quota or incur charges. No additional packages were installed for Part 4.3.

Invalid/blocked/partial model output, timeout, missing key and upstream failure produce an explicit failure, with no fabricated AI answer or SMA fallback trade. Explanations remain model-generated interpretations, not verified financial facts. Sampled Yahoo data, the simple execution model, API latency and changing provider availability limit what the results establish. Live account context is a snapshot; chat and vision answers can become old while displayed, and voice context stays fixed throughout the session.

## References checked during implementation

- [Gemini content-generation REST API](https://aistudio.google.com/api-reference/generate-content) — request/response format, system instruction, inline image and structured response fields.
- [Gemini 3.5 Flash-Lite model](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) — image input and structured output support.
- [Gemini Live API](https://aistudio.google.com/docs/live-api) and [WebSocket message reference](https://aistudio.google.com/api-reference/live) — audio format, setup acknowledgement, audio/transcription events and interruptions.
- [Gemini 3.8 Live model](https://aistudio.google.com/docs/models/gemini-3.8-live) — live audio model selection.

These references informed the adapter; the saved live responses establish what actually worked with this account on the verification date.

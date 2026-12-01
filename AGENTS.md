# Assignment 4 — Signal Desk

Use Vue, FastAPI and SQLite on localhost. Parts 4.1–4.3 are cumulative. Current scope is Part 4.3: preserve Parts 4.1/4.2 and add checked AI decisions, automated simulated accounts, grounded chat, chart vision and live two-way audio. All trading is simulated; no broker or real-money integration.

- Backend owns Yahoo integration, validation, append-only observation revisions, candle aggregation, SQLite initialization and API/WebSocket routes. Vue owns selection, rendering and clearly labeled replay controls. Browser never accesses SQLite directly.
- Use Yahoo's real WebSocket via yfinance. Never substitute generated prices or polling and claim live streaming. Record real-provider evidence separately from mocks. No credentials are required for Yahoo. Gemini credentials stay in the ignored root .env and backend only; never commit or print secrets.
- Preserve SQLite records. Never delete/reseed to improve evidence. Ignore .venv, node_modules, build output and databases. Use CREATE TABLE IF NOT EXISTS at startup.
- Timestamped quote identity is not an exchange trade ID. Keep exact duplicate suppression, append-only revisions, source-time ordering and receipt-order replay. Preserve provisional/elapsed candle state. Document sample and volume limitations honestly.
- New dependencies require student's approval. Vue/Vite, Lightweight Charts, FastAPI/uvicorn and yfinance were approved November 10, 2026. Playwright and its Chromium test browser were approved November 16, 2026. Dependencies installed transitively are locked in backend/requirements.txt and frontend/package-lock.json.
- Before committing, obtain fresh student VS Code review and browser acceptance, run backend tests and frontend production build, and review docs/evidence against actual results. Do not claim student review, GitHub publication, video accessibility, Canvas upload or class presentation without confirmation.
- Keep report.md for the current submission, maintain README, docs/design.md, AI-USE.md and evidence/evidence-log.md. Submit only report.md to Canvas; repository URL, submitted commit and an accessible 30–60 second video are required.

## Part 4.2

- Preserve docs/assignment-4-part-1-report-archive.md and existing market records. The archived Part 4.2 report is written in the student's first-person voice with accurate AI disclosure. The Part 4.1 video is not evidence of new Part 4.2 features.
- Backend owns strategy decisions, paper accounts, orders/fills, money calculations and backtests. Record config, source, receipt cutoff and assumptions with each run. Use only prices known at decision time and a later eligible quote to fill. Exclude unfinished bars; never rewrite an executed decision after late data.
- Compare SMA batch/incremental calculations against pandas (already installed) and fixed known examples. Test accounting, warmup, equality/crossovers, late revisions, future-prefix independence and restart idempotency. Keep synthetic practice and actual Yahoo evidence labeled separately.
- Keep repeatable browser tests and CI on push/pull_request. Do not claim a remote Actions run passed until verified. Student approval of the completed Part 4.1 does not establish personal review of the new Part 4.2 interface; prepare the work before requesting that review.


## Part 4.3

- Work on codex/assignment4-part3. Preserve both earlier report archives and all local database records. Root report.md is the current Part 4.3 report in the student's first-person voice, with accurate Codex disclosure and pending items labeled honestly.
- Gemini was selected and reuse of Assignment 3's existing Gemini key was approved December 1, 2026. The key is in ignored root .env; never display it, commit it or send it to the browser. Existing requests/websockets/dotenv cover this part; no new dependency approval is inferred for future additions.
- SMA supplies the eligible candidate; AI may approve or hold. Backend owns strict response validation, context identity, quote/candle freshness, account/control recheck, unique run/candle decisions, bounded automation, next-receipt execution and audit records. Never let chat, chart interpretation or audio place orders. Preserve SMA-only accounts and no-lookahead backtests.
- Use actual chart pixels for vision and Gemini Live for two-way audio; browser speech synthesis/recognition alone is not the required integration. Microphone capture requires a user click, has visible state, and stops on every failure/close path. No raw microphone/audio storage in the app.
- Keep deterministic tests isolated with AI_DISABLED=1 and temporary databases. Distinguish mocked provider checks, synthesized audio sent to a real provider, real Yahoo/model observations, and the student's actual microphone confirmation.
- Part 4.3 requires a fresh student VS Code/browser review before commit or push, then verification of the submitted commit from a clean checkout and its own remote Actions run. Earlier-part acceptance does not cover this part. Its new 30–60 second video is also the process screencast; detail the process in the report/evidence. Do not reuse an older video or claim accessibility/Canvas upload without confirmation.

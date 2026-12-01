# Signal Desk — Assignment 4.3

Local Vue/FastAPI/SQLite market dashboard. Receives Yahoo Finance WebSocket quotes through yfinance, stores observation revisions, and pushes sampled one-minute candlesticks and observed volume to Vue through a second WebSocket. Includes receipt-order replay and deliberate feed outage/reconnect controls. Part 4.2 adds two SMA overlays, crossover signals, persistent simulated accounts, and historical backtests. Part 4.3 adds Gemini-reviewed simulated trades, grounded chat, chart-image interpretation and two-way live audio. All trading is simulated; no broker integration is present.

## Start from a clean checkout

Verified environment: Python 3.14 and Node/npm. Yahoo, replay and Part 4.2 simulations require no key. The Part 4.3 Gemini features require a backend-only key in an ignored root .env. All commands below run from the repository root unless noted.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8004
```

In a second terminal:

```sh
npm --prefix frontend run dev
```

Open http://127.0.0.1:5174/. Vite proxies /api (including WebSockets) to port 8004. Keep both processes running. Use one backend worker: each worker would otherwise open a separate upstream subscription. Server binds to localhost only; feed controls are unauthenticated local demonstration controls, not deployment endpoints.

SQLite initializes automatically at backend/data/market.db using idempotent schema creation. There is no starter-data seed and no CSV dependency. Database and sidecar files are ignored. Reopening the app or restarting the backend preserves observations; do not delete the database. The backend uses the installed certifi CA bundle when SSL_CERT_FILE is unset; TLS certificate verification stays enabled.

## Use

Choose AAPL, MSFT or BTC-USD. Source age measures elapsed time since the selected quote's source timestamp; receipt age measures time since this server received it. A live label is not proof every instrument is trading: inspect source age. Status distinguishes connecting, connected/waiting, live, stale and unavailable; browser disconnection is separate. AAPL/MSFT depend on market hours and provider timing; BTC-USD may update outside equity hours. No latency guarantee is made.

Recorded replay loads up to 10,000 latest observation revisions for the selected instrument, starts at the first retained receipt and applies revisions only when their receipt is reached. Play advances one receipt every 150 ms (accelerated receipt-order replay, not original timing). Use the slider to scrub. No records means an honest empty state; there is no synthetic fallback. Live collection continues while replay is selected. Return to Live stream for the current view.

Simulate feed outage pauses the real upstream connection. Status becomes unavailable; existing chart records remain. Recorded replay still works. Reconnect Yahoo resumes the connection. This deliberate simulation is labeled separately from a natural provider failure.

## Verify

```sh
AI_DISABLED=1 .venv/bin/python -m unittest discover -s backend/tests -v
npm --prefix frontend test
npm --prefix frontend run build
cd frontend
npx playwright install chromium
npm run test:browser
```

See [design](docs/design.md), [evidence](evidence/evidence-log.md), [demo checklist](docs/demo-checklist.md), [AI disclosure](AI-USE.md) and [submission report](report.md). Live Yahoo requires network access and provider availability. Mock tests alone do not prove live success. Browser refresh and backend restart checks are documented separately. An independent clone of the published application commit passed the 12 backend tests, 5 replay tests, production build and empty-database startup on November 10, 2026; see evidence/clean-checkout-verification.json.

## Indicators, paper accounts and backtests

Scroll to **Test the SMA crossover strategy**. Default SMA windows are 3 and 8 completed one-minute sampled candles; change them to any whole lengths with 2 ≤ fast < slow ≤ 200. Current unfinished candles do not contribute. Gold is fast, blue is slow; small arrows mark crossovers without repeated BUY/SELL text. The charts initially focus on the latest 60 candles so bodies and wicks are visible. Use Recent 60 candles or Show all loaded to reset the view; scrolling and dragging explore the loaded history. The legend distinguishes crossover signals from completed fills in the trade table. An equal pair keeps the last strict side, and the first valid pair only establishes the starting side.

- **Run backtest / Saved Yahoo history** processes up to the latest 50,000 saved receipts for the selected instrument, respecting their arrival sequence and revision availability. This is historical local data; it does not download a complete exchange history. Empty history shows a message rather than inventing prices.
- **Synthetic accounting practice** is an explicitly labeled, fixed set of invented quotes for offline verification. It is never inserted into the market observation tables and is not evidence of market returns. It works from a fresh checkout without Yahoo.
- **Start paper account** creates a new, separate simulated account using real Yahoo observations. Existing history warms up indicators without historical trades; new receipts can trigger/fill orders. The worker runs even without a browser. A feed outage leaves pending orders waiting. **Stop paper account** cancels pending orders and freezes the account snapshot, including any open position. It does not delete records or force a sale.
- **Saved runs** reloads up to the 50 newest accounts/backtests. Each run keeps its original parameters, source and receipt bounds. Changing the form only changes a new run and the upper chart, not an existing account.

Defaults: $10,000 starting cash, one unit (0.01 when switching to BTC-USD), $1 fee per fill and 5 basis points adverse slippage. Long or flat, no leverage. A crossover queues an order; the next received eligible quote from a later source minute supplies its fill price. Decisions use frozen completed candles as first known, while the upper market chart can reflect later corrections. The lower charts show the run's own frozen decisions and equity. Charts retain 500 points; full orders/fills and summary performance remain saved.

See [Part 4.2 design and accounting](docs/strategy-design.md), [verification evidence](evidence/part-4.2/evidence-log.md), and the [Part 4.1 report archive](docs/assignment-4-part-1-report-archive.md).

## Continuous checks

`.github/workflows/checks.yml` runs backend tests, frontend tests/build and Chromium browser tests on pushes, pull requests and manual dispatch. The browser harness starts ports 8005/5175 with its own temporary database and `MARKET_FEED_DISABLED=1` and `AI_DISABLED=1`; it never calls Gemini or modifies the working market database. Local tests do not establish that a remote Actions run passed. The evidence log records remote run status separately after publication.

For a separate test database, `MARKET_DB_PATH` may point to a different file before startup. Market-only startup needs neither environment variable nor credentials. Gemini features need the local configuration described below. Keep one backend worker to avoid duplicate Yahoo subscriptions and account processing.

## Data limitations

These are sample-derived candles, not official Yahoo OHLCV bars or a complete exchange trade tape. Daily cumulative volume differences are attributed to the interval of the later sample; missed intervals cannot be reconstructed exactly. First samples, missing values and counter resets have unknown volume and are omitted from the histogram. Gaps are not filled. Elapsed candles remain revisable by late data. The journal retains all stored rows. The live chart shows the latest 500 stored candles; the count and replay use the latest 10,000 revisions per instrument. Materialization uses the full journal for each affected minute, including its predecessor, so display limits cannot change stored candle values. Earlier records remain in SQLite. No investment recommendations are provided.

References: [yfinance streaming](https://ranaroussi.github.io/yfinance/reference/yfinance.websocket.html), [Lightweight Charts](https://github.com/tradingview/lightweight-charts), [Yahoo Finance](https://finance.yahoo.com/). Yahoo access and permissible uses remain subject to provider terms; this is a classroom prototype.

BTC-USD volume is deliberately unknown because its provider counter semantics have not been validated as cumulative session volume. Equity volume remains a qualified observed counter difference; raw provider fields are preserved.


## Part 4.3 setup and use

Copy `.env.example` to `.env` in the repository root, enter your Gemini key locally, and restart the backend. The example names the verified REST and Live models. Existing environment variables override the file. Never paste the key into chat, add a `VITE_` key, or commit `.env`. The browser receives only configured/not-configured and model names. For offline tests, set `AI_DISABLED=1`; tests must not spend provider quota.

Scroll to **A second look before the trade**. **Create AI paper account** uses the symbol and strategy settings above and creates a separate account. **Review latest candle** asks Gemini once and can queue a checked simulated trade; **Start AI bot** does that automatically for each new completed candle, up to 10 calls/10 minutes. An eligible SMA crossover proposes buy or sell; Gemini can approve it or hold. **Pause AI bot** stops new calls and cancels pending AI orders. Filled positions remain and their marks continue updating. Backend restart pauses AI automation. Existing SMA paper accounts continue their original behavior.

The decision card shows the candidate, model explanation, checks, order/fill and resulting account. Expand earlier decisions and the AI order table for the saved history. A stale/unavailable quote, warmup, invalid response or failed provider never causes a fabricated trade. An old candle can be reviewed for a hold; only a crossover first available after account creation can authorize entry/exit.

Select a saved simulation in **Assistant context** for chat and chart explanation. **Capture & explain chart** sends the actual market chart above (including its visible symbol/mode and SMA settings); the preview shows what was sent. **Connect voice** requests microphone permission and opens Gemini Live. Ask a short question, hear its response, and use **End voice** when finished. Browser microphone access requires localhost or HTTPS. Voice receives a fixed account snapshot, displayed with its time, and ends after two minutes. Reconnect to refresh it. Text, vision and voice do not place trades.

SQLite adds AI controls, decisions, interactions and audio-session metadata automatically. Existing data is preserved. See [AI design/schema](docs/ai-design.md), [Part 4.3 evidence](evidence/part-4.3/evidence-log.md), [current handoff](docs/handoff.md), and [archived Part 4.2 report](docs/assignment-4-part-2-report-archive.md). The reviewed Part 4.3 application commit is `605118150d291de2e1497becd86a6b0e2003bcfd`. Its independent clean checkout passed 45 backend tests, 8 frontend tests, 11 browser tests, the production build and empty-database startup. [GitHub Actions](https://github.com/treyfoerster41-creator/IST-402-Project-4/actions/runs/46718991856) passed for that commit; see the [checkout record](evidence/part-4.3/submitted-checkout.json).

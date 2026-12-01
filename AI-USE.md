# AI use — Assignment 4

November 10, 2026: OpenAI Codex desktop coding agent (GPT-6 family; exact interface model identifier was not independently verified) helped interpret the pasted assignment, inspect existing project environments, implement the separate Vue/FastAPI/SQLite workstation, research official yfinance documentation, run tests/build, exercise the browser and write supporting documentation. The student then switched to a stronger model setting and requested a focused review; exact model labels were not independently verified. That review found and fixed a display-window/candle-materialization defect, a replay-request race, and upstream-close handling. No subagents were used. Tools included local terminal/file tools, web research and Codex's in-app browser. Dependencies were approved by the student before installation. The student remains responsible for code review, explanation, verification, video and submission.

Generated code of particular interest: backend/store.py identifies timestamped quote slots, hashes canonical provider payloads, appends revisions, orders source samples and aggregates volume deltas. backend/main.py manages the upstream task and downstream WebSocket. frontend/src/App.vue reconstructs only a prefix of saved receipts for replay.

Revised approach: the initial Yahoo TLS handshake failed because Python did not find a CA bundle. The agent inspected the error and configured the installed certifi bundle using SSL_CERT_FILE without disabling verification. Live observations subsequently reached the database/chart. A shutdown check also exposed the need to consume downstream WebSocket disconnects; the stream loop now waits for inbound messages/disconnect with a one-second timeout between snapshots.

No credentials, private traveler data, or prior assignment databases were copied into the new project. Synthetic test observations are kept separate from real live evidence. The student confirmed VS Code review and browser acceptance on November 10, 2026 and authorized committing. The student supplied the video link and confirmed private-browser access. Canvas upload and class demonstration remain unconfirmed.


Review prompt excerpt: “go back make sure all ist gut and then continue … dont take too too long to complete the assignement 4.1.” The response stayed within Part 4.1 and added targeted regression tests, rather than starting indicators or trading features. Evidence and submission readiness distinguish automated/agent verification from the student's confirmed review and video-access check. The agent prepared an optional 55-second copy with native macOS video tools, preserving the original. The student explicitly selected the original 1:25 recording and its Kaltura link for the report; the optional edited copy is not the submission video.

## Part 4.2 — November 16, 2026

I used Codex to help with the SMA/crossover implementation, receipt-time simulation design, Decimal accounting, SQLite persistence, Vue interface, pandas comparison tests, Playwright tests, GitHub Actions configuration, browser verification and first-person report drafting. The exact interface model identifier was not independently verified. No subagents were used. Existing pandas supplied the independent calculation reference; I explicitly approved Playwright and Chromium before installation.

A key design choice was to backtest the observation journal in arrival order and freeze completed decision inputs, rather than read the latest corrected candles and accidentally introduce future revisions. Code review also added an exit-fee check so a simulated sale cannot create negative cash. An initial browser refresh test compared rendered text with raw concatenated text and failed despite identical values; the assertion was corrected and the complete browser suite passed. These steps are recorded separately from student personal review and live-provider observations.

I have kept the report in my own first-person voice while crediting Codex for its implementation and automated checks. I reviewed the new Part 4.2 code in VS Code and accepted the browser application on November 16, 2026, then authorized publication and verification. I recorded my own silent Part 4.2 walkthrough, uploaded it to [Kaltura](https://psu.mediaspace.kaltura.com/media/t/1_b8wzer9g), and confirmed the link works in a private browser. Codex reviewed the local recording and matched the five-unit result to the saved run.

After reviewing screenshots, I asked about the crowded BUY/SELL labels and the strategy controls. Codex refined the charts with small crossover arrows, a legend, a closer initial candle view and view controls, and added plain-language help for the simulation settings.


## Part 4.3 — December 1, 2026

I asked Codex to continue the existing workstation with the Part 4.3 requirements. I selected Gemini and approved reusing the backend key already stored in Assignment 3. Codex copied it into the ignored local .env without printing it. No new packages or subagents were used for this part. The earlier statement about no credentials being copied describes Part 4.1, before this approval.

Codex generated the provider adapter, checked-decision API/worker, SQLite additions, Vue AI panel, chart capture, audio relay/AudioWorklet, tests and documentation. It read official Gemini documentation, ran mocked and browser checks, and exercised the real Yahoo/Gemini path. I confirmed that I spoke through the browser microphone and heard Gemini reply. On December 1, I also confirmed that I reviewed the Part 4.3 code and browser interface and authorized committing, pushing and verification.

One revised approach involved the audio test: the first macOS speech fixture was empty, so a successful Live connection could not establish two-way speech. Codex checked the sample count, regenerated nonempty speech with access to the local speech service, and then observed input transcription plus streamed spoken output through the actual app relay. That generated-input test is separate from my microphone confirmation. Another live review showed that the assistant needed the actual recent checked decisions as well as the current SMA candidate; that context was added to keep those two concepts distinct.

The final report uses first person because it is my project report, but generated code, agent-run evidence, personal checks and remaining work are identified separately. I have reviewed the complete new code and interface. I still need to record the Part 4.3 combined demo/process video.

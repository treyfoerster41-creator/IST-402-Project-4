# Assignment 4, Part 3 — AI-Assisted Automated Trading and Interaction

**Trey Foerster**

December 1, 2026

**Submission status:** I reviewed the Part 4.3 code in VS Code and accepted the browser application on December 1. The reviewed application is published and verified. I recorded my demo, added the link below, and confirmed that it opens in a private browser.

## What I added

For Part 4.3, I added the AI features to the same Signal Desk project I used for the earlier parts. I kept the live Yahoo feed, candlestick chart, SQLite history, SMAs and backtesting from the earlier parts. I added a Gemini decision API, an automated simulated trading account, a chatbot, chart-image interpretation and a live voice conversation.

I used Codex to help write the code, research the provider APIs, run the checks and draft the documentation. I chose Gemini so the text, vision and audio features could use the same provider. I approved reusing my existing Gemini key locally. The key stays in an ignored backend configuration file; it is not in GitHub or the browser.

## How a decision becomes a simulated trade

I kept the SMA crossover as the starting point for every trade. An upward crossover can propose a buy when the account is flat, and a downward crossover can propose a sell when it holds a position. Gemini can approve that direction or choose hold. It cannot choose the trade size or bypass the account rules.

The backend sends a snapshot containing recent market observations and timestamps, up to 20 completed candles with both SMAs, the account settings, cash, position, P/L, and recent orders, fills and checked decisions. Gemini sends back buy, sell or hold, an explanation, and the ID of the snapshot it used. Before acting, the backend checks the response format and ID, confirms the data is still recent, and makes sure the candle, account and controls have not changed. A stale or invalid response cannot place an order.

I also kept the decision separate from the fill. An approved order can use only a fresh quote received after approval, including after the time spent waiting for Gemini. Fees and slippage still apply. Duplicate requests for the same account and candle return the saved decision. AI orders expire after 30 seconds, and the bot has a limit of 10 model calls over 10 minutes per start. Pausing cancels pending AI orders but keeps a filled position visible. Everything stays simulated.

The decision card shows the SMA candidate, Gemini’s explanation, the application checks and whether the result was held, rejected, queued or filled. Cash, equity, position and realized/unrealized P/L appear beside the saved history. The [AI design notes](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/docs/ai-design.md) explain the API, checks, execution rules and SQLite additions.

## Chat, chart vision and voice

The chatbot receives the selected account’s snapshot and a short conversation history. I can ask why the account stayed flat or how its cash and equity differ. It explains the data but has no trading tools.

The vision feature captures an actual PNG of the market chart and sends it to Gemini with the symbol, chart mode, capture time, SMA settings and account context. The interface shows the image that was sent and the model’s interpretation. The model is told to acknowledge uncertainty and any mismatch between the chart and account.

For voice, the browser sends microphone audio through FastAPI to Gemini Live and plays the streamed audio response. The session receives a fixed account snapshot, so reconnecting is how I refresh its context. I personally tested this in the browser: I spoke and heard Gemini reply. Ending the session releases the microphone. Audio is not stored by the application.

## What the checks showed

In the live check Codex ran, my AAPL test account used SMA(2)/SMA(3) and received six Gemini decisions: five holds and one approved buy. A later Yahoo receipt filled one unit at **$350.119973**, with a **$1 fee**. Cash became **$9,648.88** and the position’s cost basis was **$351.12**. At the saved evidence snapshot, equity was **$9,998.76**, unrealized P/L was **−$1.24**, and realized P/L was **$0**. The [saved decision and fill evidence](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/evidence/part-4.3/live-bot.json) includes the actual context, model responses, checks and receipt identity.

I reviewed the code in VS Code and tried the full application in the browser before approving publication. Codex then reran the required checks. In total, **45 backend tests, 8 frontend unit tests and 11 browser tests** passed, along with the production build. The tests cover invalid model responses, wrong context or direction, stale data, changed controls, insufficient cash, duplicate decisions, later-receipt execution and known accounting results. Browser tests also cover missing-provider feedback, chat failure, chart PNG capture, microphone denial and microphone cleanup after a simulated audio-service disconnect. The failure tests use fake provider responses to check how my app reacts. I kept them separate from the real Gemini checks.

Separate live checks succeeded for Gemini chat, chart vision and audio. The automated audio check sent a synthesized spoken question through the actual application relay and received its transcription plus 17.26 seconds of spoken output. That transport check is separate from my own microphone confirmation. The [evidence log](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/evidence/part-4.3/evidence-log.md) links the responses, image, audio, test logs and installation record.

The GitHub Actions workflow runs the checks on pushes and pull requests with live AI disabled. [The Part 4.3 run passed](https://github.com/treyfoerster41-creator/IST-402-Project-4/actions/runs/46718991856) for application commit `605118150d291de2e1497becd86a6b0e2003bcfd`. Codex also cloned the public repository separately and checked that exact commit without copying my key or database. All 64 tests and the build passed, startup created an empty database with the required tables, and the checkout stayed Git-clean. The [checkout record](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/evidence/part-4.3/submitted-checkout.json) shows the results.

## Process and changes along the way

I started by asking Codex to continue the existing project with the Part 4.3 requirements. It archived the earlier report and added separate AI account controls so the original SMA accounts would keep their behavior. Codex generated the provider adapter, validation and audit code, interface, audio relay and tests. I chose the provider, approved the local key setup, tested the microphone, and reviewed the finished code and browser interface myself.

One check needed a different approach. The first generated speech file contained no audio frames, so a successful Live connection alone was not evidence of two-way speech. Codex inspected the file, regenerated a nonempty spoken question and repeated the check successfully. I kept that failed attempt in the evidence instead of calling it a pass. A live chat review also showed why the current SMA candidate and the actual recent AI decisions needed to be supplied separately; that context was added so the assistant can explain what really happened. During the final checkout check, one browser test sent a request before the new account finished loading. Codex fixed the test to wait for the account ID and reran the checks. The failure and fix are recorded in the evidence log.

## Limits

These results show that the full path works, from market data to a checked model decision and simulated trade. I am not claiming that the AI makes the strategy profitable. The test history is short, Yahoo prices are sampled, and the execution model does not reproduce real liquidity or market impact. Model explanations can still be wrong, and API latency or outages can cause decisions to be skipped. Chart values may include later revisions, while trading inputs stay frozen. The application is for localhost use with one backend worker, not public deployment.

## Repository and video

- **Repository:** [IST-402-Project-4](https://github.com/treyfoerster41-creator/IST-402-Project-4)
- **Part 4.3 branch:** [codex/assignment4-part3](https://github.com/treyfoerster41-creator/IST-402-Project-4/tree/codex/assignment4-part3)
- **Submitted application commit:** [`605118150d291de2e1497becd86a6b0e2003bcfd`](https://github.com/treyfoerster41-creator/IST-402-Project-4/commit/605118150d291de2e1497becd86a6b0e2003bcfd)
- **Part 4.3 demo/process video:** [Watch my Signal Desk walkthrough](https://psu.mediaspace.kaltura.com/media/t/1_zp7kz1ps) (about 1 minute 23 seconds). I recorded it myself and checked that the link works in a private browser on December 1, 2026.

**Recording note:** I’m aware that the local screen-recording file has no audio track, and I haven’t confirmed audio playback in the uploaded video. The AI voice agent itself works in the app: I tested it by speaking and hearing Gemini reply. I also included the separate [live audio test](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/evidence/part-4.3/live-audio.json) and [Gemini’s recorded reply](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/evidence/part-4.3/live-audio-reply.wav) as supporting evidence. Those checks document the working audio feature separately from my screen recording.

## Supporting documents

- [README and startup instructions](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/README.md)
- [AI data flow and SQLite schema](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/docs/ai-design.md)
- [Live chatbot response](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/evidence/part-4.3/live-chat.json) and [chart-image interpretation](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/evidence/part-4.3/live-vision.json)
- [Verification and process evidence](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/evidence/part-4.3/evidence-log.md)
- [GitHub Actions workflow](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/.github/workflows/checks.yml)
- [Agent instructions](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/AGENTS.md) and [AI-use disclosure](https://github.com/treyfoerster41-creator/IST-402-Project-4/blob/codex/assignment4-part3/AI-USE.md)

I will upload only report.md to Canvas. The source code and supporting evidence stay in GitHub.

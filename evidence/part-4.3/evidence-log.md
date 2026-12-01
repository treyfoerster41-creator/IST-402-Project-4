# Part 4.3 evidence — December 1, 2026

These technical checks were run by Codex. My personal microphone confirmation is recorded separately. Mocked responses, synthesized speech sent to a real provider, and real Yahoo/Gemini observations are different evidence. The existing market database was preserved; new schema and simulations were additive.

## What was checked

| Check | Expected | Observed / evidence |
|---|---|---|
| Backend regression and AI checks | Preserve market/accounting behavior; reject bad model output, wrong context/direction, stale data, changed controls, late responses and insufficient funds | **45 passed**. Includes valid buy/sell accounting, later-receipt fills, duplicate decision suppression, order expiry/restart, read-only chat/vision, sanitized provider errors and audio disconnect cleanup. [Log](backend-tests.txt). |
| Frontend unit checks | Preserve SMA reference, unfinished-bar and receipt-order replay behavior | **8 passed**. [Log](frontend-tests.txt). |
| Browser checks | Existing flows plus AI account persistence, missing-key state, chat failure, actual PNG capture, microphone denial, PCM packet creation and microphone cleanup after mocked service failure | **11 passed**, isolated database with Yahoo/AI disabled. Mocked provider/UI checks are explicitly labeled in test names. [Log](browser-tests.txt). |
| Production build | Vue components, charts and audio code compile | Passed. [Log](frontend-build.txt). |
| Real Yahoo → SMA → Gemini → checked simulated outcome | Valid structured response matched to frozen context; later fresh quote fills approved order | Six real Gemini decisions: five holds and one approved buy. The buy filled one AAPL unit at **$350.119973**, with **$1 fee**, on receipt **172189**. Cash became **$9,648.88**, basis **$351.12**. The saved snapshot shows equity **$9,998.76**, open P/L **−$1.24**, realized P/L **$0**. These are one snapshot, not fixed future values. [Full decision/order/fill evidence](live-bot.json). |
| Real grounded chat | Send account/market snapshot and return an explanation | HTTP 200 from `gemini-3.5-flash-lite`, explaining actual cash, one-unit position and equity. [Initial response/context](live-chat-initial.json); [refined decision-aware response/context](live-chat.json). |
| Real chart vision | Send actual chart pixels and metadata, not just textual OHLC values | HTTP 200 from `gemini-3.5-flash-lite`. [PNG actually sent](chart-sent-to-gemini.png), [response/context](live-vision.json). |
| Real Live API audio through application relay | Receive speech input transcription and streamed spoken response | `gemini-3.8-live` transcribed a synthesized spoken question and returned **828,480 bytes / 17.26 seconds** of PCM audio through FastAPI. This checks transport/model behavior, not a human microphone. [Events](live-audio.json), [returned audio](live-audio-reply.wav). |
| Personal microphone/speaker test | I speak in the browser and hear Gemini answer | I answered **“Yes, I spoke and heard Gemini reply”** on December 1. Session metadata also records microphone input and model audio output; no microphone recording was saved. [Metadata](audio-session-metadata.json). |
| Browser/runtime inspection | Chart preview, model results and account state remain usable | Agent-controlled browser recorded no JavaScript page errors during the live chat/vision check. [Interaction screenshot](ai-workspace.png), [saved filled-decision view](ai-decision-overview.png). |
| Isolated installation | Install locked packages without copying the working database or key; run all checks | **Passed** fresh venv/pip installation, npm ci, all 64 tests and the build. The final UI build/browser checks were repeated after adding saved-decision inspection. [Record](clean-install.json) and clean-* logs. This is an uncommitted source snapshot over a separate clone, not yet the final submitted-commit checkout. |

The real bot used AAPL, SMA(2)/SMA(3), $10,000 starting cash, one unit, $1 fee and 5 bps slippage. The saved run is `856d1a1f-646e-4f4c-97bc-0f5a86ec0c1d`. Automation was paused after verification to stop further model calls; the filled position remains. Chat/vision used the selected account and the visible market chart. Microphone confirmation does not imply personal review of every code file.

The backend restart also preserved the filled trade and left AI automation paused: [restart proof](restart-proof.json). The earlier Part 4.2 report archive was checked byte-for-byte against its original. A scan found no configured key in tracked/new deliverables or the frontend build.

## Process account and revised approaches

| Instruction / choice | Implementation | Verification / change |
|---|---|---|
| “continue with” Part 4.3 in the existing workstation | Archived Part 4.2 report; separate Part 4.3 branch; reused journal/account engine | Earlier backend and browser checks still pass; old report/evidence remain. |
| I chose Gemini and approved key reuse | Backend-only ignored .env; existing REST/WebSocket packages | Live text and audio setup succeeded. No new dependency was needed, no secret was printed or sent to Vue. |
| SMA and AI must work together | SMA proposes the eligible direction; strict AI response may approve or hold; backend rechecks at application time | Mock tests reject extra fields, invalid JSON/action/context, conflicting direction and stale/changing state. Actual live buy reached a later receipt and the ledger. |
| Avoid a trade using quotes that arrived while AI was thinking | Freeze order decision cursor after the response, not at request start | Regression verifies a quote processed during inference cannot fill the newly approved order. |
| First audio test produced no reply | The initial macOS `say` fixture had zero PCM frames, even though setup succeeded | [Initial failed check](audio-initial-check.json) is retained. Regenerated the fixture with local speech-service access, asserted nonempty audio, then observed the real round trip. I subsequently confirmed my own microphone worked. |
| Live chat called the current candidate the latest decision | Added three actual recent checked model decisions and a readable UTC timestamp to snapshot context; clarified live paper source versus receipt-order historical warmup | Provider context now distinguishes a proposed direction from past checked decisions. Answers are safely rendered as text with limited bold formatting. |
| Required failures must be visible | Provider failure has no fallback action; voice closes resources on denial/disconnect | Unit tests cover bad packets/disconnection; browser tests verify 16 kHz PCM frames and ended microphone tracks after a mocked live-service failure. |

Codex generated the new backend modules, Vue panel, audio processor and tests. I chose the provider, authorized the local credential reuse and performed the microphone check. On December 1, I confirmed my full VS Code/browser review and explicitly approved commit, push and verification. The report, design notes and this log explain the implementation; my selected demo/process recording is now linked below; its recording limitations are stated separately from the application checks.

## Remaining submission action

I have supplied the selected Part 4.3 video link and confirmed private-browser access. The report contains the repository, application commit, video and supporting evidence. I still need to upload only report.md to Canvas. The selected recording is about 1:23 and its local file contains no audio track; these are recording limitations, not a claim that every video requirement was met. Canvas upload remains unclaimed.

## Student acceptance

December 1, 2026: in response to the explicit question about reviewing the Part 4.3 changes in VS Code and accepting the full browser interface, I said, “i just reviewed everything so commit push and verify.” I also asked for a short video checklist and for the report to stay in first person and sound like my writing. This authorizes publication; it does not claim the new video or Canvas upload is complete.


## Publication and submitted-commit verification

I authorized publication after my December 1 review. The final application/test commit is [`605118150d291de2e1497becd86a6b0e2003bcfd`](https://github.com/treyfoerster41-creator/IST-402-Project-4/commit/605118150d291de2e1497becd86a6b0e2003bcfd) on `codex/assignment4-part3`. [GitHub Actions](https://github.com/treyfoerster41-creator/IST-402-Project-4/actions/runs/46718991856) completed successfully for that exact commit; [saved CI metadata](application-ci.json) records all steps.

Codex cloned the public repository with credential helpers disabled. The first checkout check exposed a test synchronization problem: the test read the previous account header before the new account selection had loaded, sending `POST /api/ai/decisions/` with no ID and receiving HTTP 404. It did not indicate an invalid trade. The test now waits for successful creation and for the selector to equal the new account ID. [Initial failure and fix](checkout-initial-failure.json), [original failure log](checkout-initial-browser-failure.txt).

The independent clone then fetched and checked out `605118150d291de2e1497becd86a6b0e2003bcfd` without source overlays. Its freshly installed dependency environment was retained because the pinned Python and npm dependency files were unchanged by the test-only fix. **45 backend tests, 8 frontend tests, 11 browser tests and the production build passed.** A separate startup created an empty SQLite database with the market, simulation and AI tables; AI was unconfigured/disabled, Yahoo was disabled for this offline check, and the browser WebSocket returned zero observations. Git status was clean afterward. This proves reproducible startup and application checks, not an additional live-provider run. [Complete record](submitted-checkout.json), [backend](submitted-backend.txt), [frontend](submitted-frontend.txt), [build](submitted-build.txt), [browser](submitted-browser.txt), [startup](submitted-startup.txt).


## Selected student recording and access confirmation

On December 1, 2026, I selected [this Kaltura video](https://psu.mediaspace.kaltura.com/media/t/1_zp7kz1ps) for Part 4.3 and said that it works in a private browser. The corresponding local file, `Screen Recording 2026-12-01 at 2.19.11 PM.mov`, was inspected with native AVFoundation: duration **82.50 seconds**, **zero audio tracks**. Sampled frames show the saved AAPL account with one unit, changing equity/open P/L, the checked HOLD explanation, and automation moving from paused to running with a newer decision. At the sampled chat/vision section, the answer panels were empty and voice was off; those frames do not establish a complete live chat/vision/audio demonstration.

I explicitly chose to keep this approximately 1:23 recording and asked that the report acknowledge the audio issue while explaining that the live voice agent works. The local file's missing audio is verified; audio playback in the uploaded Kaltura version was not independently verified. The text-only web reader could not access the Kaltura page, so private-browser accessibility is my own confirmation. The application’s separate live chat/vision responses, synthesized-input real-provider audio round trip, and my earlier confirmation that I spoke and heard Gemini remain the supporting feature evidence. No new human-microphone test or full video compliance is claimed here. [Recording metadata](student-video-review.json).

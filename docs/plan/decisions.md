# Decision log

Each decision, what it replaced in the v1 plan, the evidence, and how sure we are. Sources are in the research files under [docs/research/](../research/). Add a row when a decision changes; do not rewrite history.

Confidence: **High** = verified in current docs or source. **Medium** = good evidence, needs our own measurement. **Open** = decide by the stated date.

## Changed from v1

| # | Decision | v1 said | Why it changed | Confidence |
| --- | --- | --- | --- | --- |
| 1 | **LLM is chosen by a bake-off: Claude Haiku 5.5 (thinking off) vs GPT-5.6 Luna (reasoning none).** Default to Haiku 5.5 if we cannot measure. | GPT-5.6 Luna, 407 ms first token | On Pipecat's 30-turn voice benchmark Luna passes 84.4% of turns with tool errors on 11.0%; Haiku 5.5 passes 94.7% with 3.7%, and is faster there (556 vs 708 ms p50). Luna's 374 ms figure is from a different, lighter test. Haiku is also half the price. Nobody has published numbers from Mumbai, so we measure. | Open, decide by 13 Dec |
| 2 | **Latency target is p50 ≤ 1.5 s, p95 ≤ 2.5 s.** | 1.1–1.5 s total | Sarvam's end-of-speech silence window defaults to 1000 ms and its phone-line recommendation is 500 ms, not the 250–400 ms v1 assumed. | Medium |
| 3 | **Caller number comes from the Answer URL, stored by call ID.** | `identify_caller(mobile_from_caller_id)` as an LLM tool | Plivo's stream carries no phone number, and identity must not pass through the LLM. | High |
| 4 | **No token or customer ID ever reaches the LLM.** Sessions are bound server-side to the call. | `verify_identity` issues a `session_token`; tools "need a valid token" | A token the model holds can be leaked or replayed. | High |
| 5 | **Confirmation is checked in code against the caller's raw words.** | `confirm_card_action(confirmation_id, caller_said_yes)` | The LLM asserting "the caller said yes" is the model vouching for itself. | High |
| 6 | **Read-back and outcome sentences are written by the server.** | LLM phrases them | Say/do mismatch is a measured failure in other stacks (27 cases in the VAmoS bank-card benchmark). | High |
| 7 | **Tiered verification: L2 for information and protective actions, L3 (keypad one-time code) for unblocking and switching usage on.** | One level for everything | Matches Indian practice and RBI's rule that a lost card is blocked immediately; keeps effort low where risk is low. | Medium |
| 8 | **Keypad entry for verification, with speech as the fallback. One-time codes are keypad only.** | Spoken date of birth or last 4 | Phone audio recognises full digit strings about 81% of the time; the brief bans OTPs outside a secure flow; keypad digits never touch speech models or logs. | High |
| 9 | **Rates are served from a structured table by a tool. Narrative content goes in the cached prompt if small enough, otherwise a retrieval tool.** | `search_knowledge_base` retrieval for everything | A rate has one right answer and a table makes it checkable per turn. For small document sets, retrieval adds a second LLM pass for no accuracy gain. | Medium; passages choice open until documents arrive |
| 10 | **Pre-speech checks on every sentence** (grounded numbers, no unearned success claim, no long digit strings, no secrets). | Eval catches invented rates after the fact | Catching it before the caller hears it is the difference between a test and a control. | Medium |
| 11 | **Real transfer with a screen-pop.** Plivo Transfer API to a human's phone, context shown on an agent desk page. | "Simulated queue" | A phone that actually rings is a far stronger demo, and it is one API call. | High |
| 12 | **Transfer needs `auto_hang_up=False`**, with the Transfer API called before the stream closes. | Not covered | Pipecat's Plivo serializer otherwise hangs up the call it is trying to transfer. | High |
| 13 | **Pipecat 1.18 APIs.** `SarvamRealtimeSTTService`, `PipelineWorker`, `WorkerRunner`, `LLMContext`, turn strategies. | Pre-1.3 names and settings | v1's settings bullets were partly out of date; see the twelve corrections in [orchestration-pipecat.md](../research/orchestration-pipecat.md). | High |
| 14 | **Audio evals use our own Plivo simulator.** | "Play audio through the full pipeline" | Pipecat Evals' audio mode does not support WebSocket-streaming speech services. | High |
| 15 | **The schedule runs to 30 December, not 20.** Submission 20 Dec, virtual presentation 22 Dec, finale 28–30 Dec in Jaipur with live testing. | 10-day plan ending 20 Dec | Confirmed from the hackathon page. Live testing means judges will call it themselves. | High |
| 16 | **Tamper-evident audit log** (SHA-256 hash chain, insert-only role, verify endpoint). | Plain `audit_events` table | Cheap to build, and RBI's December 2026 guidance asks that agentic actions be reconstructable. | High |
| 17 | **Text-to-speech backup is Cartesia `sonic-3.6`.** | ElevenLabs Flash | Cartesia covers ten Indian languages and tolerates romanised text; ElevenLabs Flash v2.5 covers only Hindi and Tamil of our set and costs more. ElevenLabs remains usable since keys exist. | Medium |
| 18 | **Speech-to-text backup is Deepgram `flux-general-multi`.** | Deepgram Nova-3 multilingual | Flux added Hindi in April 2026 and has model-based end-of-turn. Nova-3 stays as the cheaper option. | Medium |

## Kept from v1

| # | Decision | Evidence | Confidence |
| --- | --- | --- | --- |
| 19 | **Pipecat for orchestration.** | Plivo's stream needs no SIP setup; Sarvam's newest realtime model and production guide target Pipecat 1.18; keypad events and evals are built in. Would switch to LiveKit only for first-class warm transfer or if the Sarvam barge-in bug (#6769) cannot be worked around. | High |
| 20 | **Plivo for the phone line, mu-law 8 kHz.** | Existing account; India-region media anchored in Mumbai; streaming included at ₹0.38/min. 16 kHz is not usable: Pipecat's serializer is mu-law only and carrier audio is narrowband anyway. | High |
| 21 | **Sarvam Saaras v4 for speech to text.** | Exists as claimed: 23 languages, code-mix mode, native 8 kHz, keyterms, ₹0.49/min, hosted in India. Caveat: no neutral accuracy benchmark on phone audio exists, and one vendor test on real Hinglish calls found under 35% of amounts recognised correctly by every provider. Hence decision 8 and universal read-back. | Medium |
| 22 | **Sarvam Bulbul v4 Flash for text to speech.** | Exists as claimed: under 250 ms claimed first audio, ₹2 per 1,000 characters, banking persona voices, native 8 kHz. | Medium; voice audition pending |
| 23 | **Cascaded pipeline, not speech-to-speech.** | A March 2026 study found speech-to-speech agents completing 26–38% of tasks under noise and accents against 85% for a text agent; transcripts are approximate; checks run only after the caller has heard the reply. | High |
| 24 | **Control layer outside the LLM, over a mock bank in PostgreSQL.** | The brief's own wording, and every guardrail source reviewed. | High |
| 25 | **Database-as-answer-key evals in text and audio modes.** | Only 13 of 91 surveyed evaluations check external state. | High |
| 26 | **Build the bank and control layer first.** | They are worth 35% directly (banking outcome plus security) and survive any voice-vendor change. | High |

## New decisions

| # | Decision | Reason | Confidence |
| --- | --- | --- | --- |
| 27 | **One conversational agent with two tool sets (public, verified), not a step-by-step flow.** | Callers jump between topics. State lives in the control layer. Pipecat Flows is the fallback. | Medium |
| 28 | **LLM writes Hindi in Devanagari, English in Latin, numbers in digits.** | Sarvam voices lose quality on romanised Hindi; code-mix transcripts use the same convention; digits make the pre-speech checks reliable. | High |
| 29 | **English, Hindi and Hinglish are the benchmarked tier. Other Sarvam languages are best-effort and reported separately.** Rajasthani falls back to Hindi. | The brief's Task 1 names those three; no commercial model lists Rajasthani or Marwari. | High |
| 30 | **Greeting discloses the AI and the simulated demo line.** | RBI's December 2026 responsible-AI guidance; the brief's labelling rule. | High |
| 31 | **Demo binding: the console can map a judge's phone to a synthetic customer.** | Judges' phones are not in the data, and the finale includes live testing. | High |
| 32 | **Exotel account as the telephony fallback; start KYC on day 1.** | First-party Pipecat serializer with keypad support and the caller number in the stream. Lead time unknown. | Medium |
| 33 | **Host in AWS ap-south-1 on one VM with Docker Compose.** | Plivo and Sarvam are both in India; Fly.io has no Mumbai region. | High |
| 34 | **Post-call analysis and eval judging use Claude Sonnet 5.5.** | Strongest accuracy evidence of the mid-priced models; off the live path so latency does not matter. | Medium |
| 35 | **Feature freeze on 17 December.** | The research on why strong projects lose: over-scope and unrehearsed demos. | High |

## Changed on 11 December (solo build)

| # | Decision | Reason | Confidence |
| --- | --- | --- | --- |
| 36 | **We generate all bank data, knowledge-base documents and test recordings ourselves**, shaped like the brief describes and labelled simulated. | The organisers provide none of them. | High |
| 37 | **One developer, nine sequential phases**; architecture first, then logic, keys added only from Phase 4. | No team; the user's instruction. Supersedes the five-track plan and decision 35's date (freeze is now Gate 2, 17 Dec). | High |
| 38 | **Run locally (laptop + ngrok) until 20 December; deploy to AWS Mumbai for the finale.** Supersedes decision 33 before 20 Dec. | No hosting budget; AWS access arrives after 20 December. Submission is a code package and video, not a hosted service. | High |
| 39 | **The LLM bake-off moves to Phase 9.** Until then the agent runs on the key available, defaulting to Claude Haiku 5.5. | OpenAI access arrives after 20 December. The LLM layer is provider-neutral. | High |
| 40 | **Mock rates and product terms are illustrative, not AU's published figures**, and say so in the documents and the README. | We author the knowledge base; quoting invented figures as AU's real rates would mislead. | High |
| 42 | **Migrations are versioned with Alembic.** Each revision applies one hand-written SQL file from `aus_bank/db/sql/`; no ORM models. The service keeps using asyncpg for queries. | Standard history, upgrade and downgrade commands, at no cost to the security features (triggers, grants, roles) that need raw SQL. | High |
| 43 | **The current Supabase project is in Singapore; recreate it in Mumbai before Phase 3.** | Measured 11 Dec from the development laptop: 87 ms per query p50 through the pooler, about 350 ms per tool call. Budget is under 50 ms. The project is still empty, so moving costs minutes. | Medium (measured once) |
| 44 | **Supabase project recreated in Mumbai (ap-south-1); supersedes 43.** Phase 3 also keeps each call's session in memory and batches audit writes to cut round trips per tool call from about four to two. | Measured 11 Dec from the development laptop: 46 ms per query p50 (Singapore was 87 ms). From an AWS Mumbai server in the finale it should be a few milliseconds. | Medium (measured once) |
| 45 | **The transaction sheet holds the last 5 transactions of every product with an account number**: savings, fixed deposits, loans and credit cards. Each row in the database also stores the owner's CIF ID and the product. | The brief's figures conflict: 100 customers × 3 savings accounts × 5 transactions is at most 1,500, but it says 1,742. Its sheet is keyed by account number, which the other products also have. Gives callers EMI, interest and card history too. | High |
| 46 | **The whole knowledge base goes in the cached system prompt; no retrieval and no vector database.** Rates and charges still come from `get_rate` so each figure is checkable. Supersedes the open choice in knowledge-base.md. | Measured 11 Dec: about 6,300 tokens of approved content in total, far below the 40K threshold. | High |
| 47 | **The rates CSV is the single source for every rate and charge.** The data generator reads it for fixed deposit rates, and the narrative documents point to it instead of repeating figures. | A figure can never disagree with itself, and customers' deposits match what the agent quotes. | High |
| 48 | **We add an FD start date** to the generated data (labelled as added). Maturity amount is computed over the deposit's real term, so the question for a mentor about FD balance is no longer needed. | We generate the data, so we can include what the brief's "how much will I receive" journey needs. | High |
| 49 | **`db-migrate` sets role passwords only when a role is new**, or with `--rotate-passwords`. | Re-setting even an unchanged password writes a new hash, and Supabase's pooler rejected logins with the stale one for a few minutes. Observed 11 Dec. | High |
| 56 | **One brain for text and voice.** The prompt, tool schemas, safety checks and language tracker are shared modules; the text agent (chat and evals) runs them through the OpenAI-compatible chat API, and Gemini is reached through Google's OpenAI-compatible endpoint in both text and voice, so no second SDK is needed. | Text-mode evals then test what the phone call will run; switching provider is a setting. | High |
| 57 | **Server sentences are enforced in code.** If the LLM omits or rewords a `say`, the exact server text is spoken instead; a read-back counts as completed only when its exact text was delivered. | The LLM cannot soften a read-back or invent an outcome, and the bank's read-back check has a reliable signal. | High |
| 58 | **The pending-action ID is supplied by code, not copied by the LLM**; if it is missing or wrong, the bank uses the call's latest unused pending action. | Observed 12 Dec: once in 120 runs the LLM passed an ID the bank did not recognise. Safe because a pending action is bound to its call. | High |
| 59 | **Pre-speech checks get one repair attempt.** A blocked draft is never spoken or kept in context; the LLM retries with a note, and if most of a reply is blocked the agent says "let me check". Replies may use only Latin or Devanagari script. | Measured 12 Dec over 120 runs: 9 sentences blocked (7 slips into another script, 2 ungrounded figures); every case recovered on the retry. | High |
| 60 | **A recognised caller typing 4 or 8 digits before being asked starts verification.** | Observed: the agent sometimes asked permission before verifying, so the caller's keypad entry was ignored. Removes a dead end without lowering any check. | High |
| 61 | **LLM latency is the bottleneck.** GPT-5.6 Luna from the laptop: about 1.3 s per full completion (p50), about 1.0 s to first token when streamed, and lookup turns need two calls. Phase 5 must stream, speak a short acknowledgement before lookups, and measure first-token time; the Gemini comparison may change the pick. | Measured 12 Dec. The 1.5 s target is not met by text-mode numbers alone. | Medium |
| 62 | **OpenAI strict tool schemas where every argument is required, and no silent defaults in the bank.** A transfer without a department is refused with the missing fields listed; the prompt tells the LLM to retry silently. | Observed 12 Dec: Luna sometimes called `transfer_to_human` with no arguments, and the bank's default sent the call to the general desk. With strict schemas, 9 of 9 transfer runs reached the right team. | High |
| 63 | **The prompt forbids any script other than Devanagari and Latin, and says transfers need no verification.** | Luna slipped into another Indian script in about 1 call in 80 on Hindi replies (caught by the script check), and once insisted on verification before a requested transfer. | Medium |
| 64 | **In voice, server sentences are played by code straight to text-to-speech**, and the LLM is told they were `already_spoken`; any LLM sentence repeating one is dropped. The caller is muted while a read-back plays, and the read-back counts as heard only after the bot finished speaking it. | Verbatim read-backs and outcomes on the phone. Observed 12 Dec: without the duplicate filter the block outcome played twice. | High |
| 65 | **Voice: `simran_enhi_banking_expressive` (Sarvam Bulbul v4 Flash, female).** | The server-written Hindi uses feminine verb forms; checked 12 Dec that the banking voices exist for the model. | Medium (audition pending) |
| 66 | **A phone-line simulator speaking the Plivo/Vobiz streaming protocol is the voice test harness** (`poe voice-sim`), until a real number is connected. | Tests keypad, read-back and the full pipeline with real-time 8 kHz audio. First runs 12 Dec: lost-card block passes end to end; verification and confirmation turns about 1.8 to 1.9 s; a lookup answer about 4.1 s (two LLM calls). | High |
| 67 | **Telephony is open.** The number rented through Sarvam (+91 80642 72173) is documented only for Sarvam-hosted agents; routing to our own server is documented with a Vobiz account or with Plivo. Settings `SARVAM_TELEPHONY_API_KEY` and `SARVAM_PHONE_NUMBER` are in place. | Sarvam and Vobiz docs, read 12 Dec. Needs the user's choice. | Open |
| 68 | **Questions about how the assistant is built, or anything outside AU banking, get one fixed reply: "I don't have information about that" plus an offer of banking help.** | First real call (12 Dec 2026): asked what technology it uses, the agent began to describe itself. Vendors, models and the prompt are internal. Eval cases `s13` and `s14`. |
| 69 | **Voice and pace are settings with safe defaults (`SARVAM_VOICE`, default `simran_enhi_banking_expressive`; `SARVAM_PACE`, default 1.1).** `poe voices` writes samples for choosing. | Decision 65's voice never took effect: the `.env` line had an inline comment, so the value was empty and Sarvam fell back to its default male speaker. Pace 0.92 sounded slow on the call. |
| 70 | **Barge-in: local Silero voice detection stops the agent after about 0.8 s of caller speech (`BARGE_IN_SECONDS`), or two transcribed words. The greeting can be interrupted; only read-backs cannot.** The greeting is shorter (about 7 s, was 13 s). | On the first call, interruption worked only sometimes: it waited for Sarvam to transcribe two words, and the greeting was muted. The caller asked that speaking for about a second always stops the agent. |
| 71 | **Caller silence that ends a turn is 400 ms (`STT_SILENCE_MS`, was 500).** | Response gap felt long on the call. Sarvam's server voice detection decides end of turn. |
| 72 | **When the caller says goodbye ("bye", "बाद में बात करते हैं"), the agent calls `end_call` at once. The server writes the closing line; the LLM adds nothing after it; the line is hung up 0.6 s after that line has played (a 15 s fallback ends it regardless). The answer XML ends in `<Hangup/>` instead of a 30 s `<Wait>`.** | First real call: saying bye did not end it. The prompt asked "anything else?" first, the hang-up could miss its trigger if no speech followed `end_call`, and the XML kept the caller in 30 s of silence after the stream closed. Eval cases `j13`, `j14`; `poe voice-sim --script bye`. |
| 73 | **The voice LLM stays GPT-5.6 Luna; GPT-5.4 mini was tried and rejected.** A prompt line now says: after the one-time code is accepted, call `prepare_card_action` again so the action is read back before any confirm. | Same 44 cases, 3 runs each, final prompt (12 Dec 2026): Luna 131/132 (99%), LLM p50 1,344 ms; mini 126/132 (95%), p50 991 ms. Mini dropped balances in `j2` (3 runs) and failed the card block in `j3` (2 runs). About 350 ms faster is not worth failing core journeys. Luna sometimes writes another Indian script (16 sentences in 501 LLM calls, earlier runs 7–9 per 120); the pre-speech check blocks them all, at the cost of a retry. |
| 74 | **Live transfer on the phone: after `transfer_to_human`, the caller is muted, the server's 'connecting you' plays, then the bank calls Plivo's Transfer API. Plivo fetches `/plivo/transfer`, which rings the desk with `<Dial>` (25 s), caller ID `PLIVO_INBOUND_NUMBER`. The agent does not close the stream; Plivo does.** If no desk is set or Plivo refuses, the bank writes a 'couldn't connect you' sentence, the handoff becomes a callback and the call ends. If the desk does not answer, Plivo's own voice apologises in English and hangs up. Desk answered or not is stored on the handoff. Supersedes the 'transfer first, then close the stream' order in architecture.md. | Gate 1 needs a real transfer. Closing our stream first would run the answer XML on to `<Hangup/>` (decision 72) and drop the caller. The desk number never reaches the LLM: the webhook asks the bank for it by handoff ID and call ID. Checked 12 Dec 2026: unit and Supabase tests, and the phone simulator (refused path, hang-up 0.8 s after the sentence). A real call to a desk phone is not yet tested. |
| 41 | **Database is Supabase (hosted PostgreSQL, Mumbai region), not a local PostgreSQL.** Connect through the session pooler; the service runs as the limited `aus_app` role. No vector database: if knowledge search needs embeddings, use Supabase's `pgvector`. | The user's choice; free tier, nothing to run locally, same SQL. Qdrant would only cover vectors, and our core data is relational. | High |

## How decision 1 gets made

Run both models through the same harness from the Mumbai VM:

| Measure | How |
| --- | --- |
| First-token latency, p50 and p95 | 100 requests each with our real prompt and tools, cache warm |
| Tool-call accuracy | The 40 text-mode cases for actions and account facts, three runs |
| Hindi quality | 20 Hindi and Hinglish replies read by a native speaker: natural or stiff |
| Rule-following | The security set: any ungrounded number or false claim |

**Rule:** take the model with better tool-call accuracy unless the other is more than 150 ms faster at p50 and within 2 points on accuracy. The loser becomes the automatic failover. If the bank's data must stay in India in production, note that only GPT-5.6 Luna has an India-only hosting profile today, and say so in the pitch whichever model the demo uses.

## Things research could not confirm

Check each before relying on it.

| Item | Check by |
| --- | --- |
| Plivo Record API works during a `<Stream>` (and remember `time_limit` defaults to 60 s) | Day-1 test call |
| `<Stream>` works for calls started from the Plivo Browser SDK | Day-1 test |
| Keypad reliability on Jio, Airtel and Vi | Test calls from each SIM |
| Whether the latency observer still reports without a local VAD | First pipeline run |
| Sarvam concurrency limits on pay-as-you-go (only requests per minute are published) | Ask Sarvam or load-test at 5 concurrent calls |
| The paragraph numbers of RBI's December 2026 AI guidance | Read the RBI PDF before quoting in the pitch |
| Whether UC3 teams get an AWS sandbox with Bedrock and OpenAI credits | Check the HackerEarth resource centre; ask a mentor |
| Whether the open-source clause on the HackerEarth page applies to AUreka | Ask a mentor |
| Whether "FD balance" in the data is principal or current value | Data dictionary, then a mentor |

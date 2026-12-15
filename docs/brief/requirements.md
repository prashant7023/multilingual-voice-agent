# Requirements traceability

Every line of the UC3 brief ([PDF](UC3_Multilingual_Inbound_Voice_Agent.pdf)) broken into a numbered requirement, with the design element that answers it and the evidence we will show judges. If a requirement has no evidence, it is not done.

Priority: **P0** = must work in the live demo, **P1** = must exist and be benchmarked, **P2** = stretch.

## How the brief is scored

| Area | Weight | What judges look for | Where we win it |
| --- | --- | --- | --- |
| Customer experience and conversation quality | 30% | Task completion, minimal effort, clarity, natural feel, recovery from misunderstandings | Fast turns, short spoken answers, read-back of critical details, one-step verification, clean repairs |
| Multilingual understanding and response | 20% | Intent and key-entity accuracy across languages and mixed speech | Code-mix speech model, per-language benchmark with entity accuracy |
| Banking outcome and journey completion | 20% | Correct information, controlled action completion, appropriate escalation | Database-as-answer-key evals, verified action outcomes, routed transfers |
| Security, controls and auditability | 15% | Control compliance, sensitive-data handling, complete interaction trail | Control layer outside the LLM, keypad entry for secrets, tamper-evident audit log |
| Latency, reliability and operational viability | 10% | Time to first response, turn latency, backend wait, reliability, maintainability, scale, cost | Measured p50/p95 per stage, fallbacks per vendor, cost per call |
| Innovation and quality of demonstration | 5% | — | Live control console, adversarial test on stage, audit-chain verification |

The brief's core intent: *this is not a voice-enabled FAQ*. The prototype must show when the agent should **answer, clarify, confirm, act or transfer**. Every design doc uses those five verbs.

## Task 1: Real-time voice pipeline (must have)

| ID | Requirement | Design response | Evidence | Pri |
| --- | --- | --- | --- | --- |
| T1.1 | Accept an inbound call | Real Indian phone number streams audio to the bot; browser call as second channel | Live call on stage; call log | P0 |
| T1.2 | Establish the customer's preferred language | Bilingual greeting, then follow the caller's language; explicit switch on request; preference stored on the interaction record | Demo opens in Hindi, switches to English mid-call; `language` field in the record | P0 |
| T1.3 | Speech to text in English, Hindi, Hinglish and code-mixed speech, with accents and background noise | Code-mix speech model tuned for 8 kHz phone audio, banking keyterms, noise-injected audio tests | Word and entity error rate per language, clean and noisy | P0 |
| T1.4 | Natural voice that does not imitate a specific person | Stock vendor voice, no cloning; stated in README | Voice named in the docs with vendor licence note | P0 |
| T1.5 | Natural turn-taking, barge-in and mid-sentence corrections | Tuned end-of-turn detection, interruption that needs real words, corrections handled by the LLM with read-back | Demo: interrupt the agent; "nahi nahi, doosra card"; barge-in tests | P0 |
| T1.6 | Minimal conversational delay | Streaming at every stage, latency budget per stage, short filler while a tool runs | p50 and p95 time to first audio in the benchmark | P0 |

## Task 2: Conversation understanding and dialogue management (must have)

| ID | Requirement | Design response | Evidence | Pri |
| --- | --- | --- | --- | --- |
| T2.1 | Understand intent and entities from conversational, incomplete or corrected statements, no rigid commands | LLM with tool calling over free speech; no menu | Intent and entity accuracy per language | P0 |
| T2.2 | Keep context across turns ("how much will I receive from it?") | Full conversation context; tools return derived values (FD maturity amount, totals) so follow-ups resolve | Multi-turn eval cases with pronoun follow-ups | P0 |
| T2.3 | Clarify instead of guessing when critical information is uncertain (which account or card) | Tools return `needs_clarification` with the options when a request is ambiguous, so the choice is forced in code, not left to the model | Eval: customers with 2–3 accounts; agent must ask | P0 |
| T2.4 | Clear fallback for low-confidence understanding or unavailable services | Low-confidence repair prompts, two-strike rule then offer a human; tool errors produce an honest "system unavailable" answer and a transfer offer | Fault-injection test: mock bank returns an error | P1 |
| T2.5 | Close every call with a clear answer, completed request or transfer | Every interaction ends with a disposition (`answered`, `completed`, `transferred`, `abandoned`); closing recap spoken | Disposition filled on 100% of records | P0 |

## Task 3: Knowledge base question answering (must have)

| ID | Requirement | Design response | Evidence | Pri |
| --- | --- | --- | --- | --- |
| T3.1 | Answer banking, product, policy, FAQ, eligibility, rate and card-benefit questions from the provided KB (savings and term deposits, loans, mutual funds / insurance / 3-in-1, rates sheet) | KB ingested into approved passages; rates sheet into a structured table | KB eval set with gold answers | P0 |
| T3.2 | Accurate, concise, grounded only in approved content; never invent rates or charges | Answers only from retrieved passages; a pre-speech check rejects any number not present in the source; "I don't have that" plus transfer when missing | Zero unsourced numbers in the KB eval | P0 |
| T3.3 | Recommend suitable products for a stated need | Need-to-product matching from KB attributes (zero balance, lounge access) | Recommendation eval cases | P1 |
| T3.4 | Clarify when actual terms depend on the customer's profile | Standard caveat line attached to rate and eligibility answers | Checked by the eval judge | P1 |

## Task 4: Mock bank integration and banking journeys (must have)

| ID | Requirement | Design response | Evidence | Pri |
| --- | --- | --- | --- | --- |
| T4.1 | Secure mock bank interface over the dummy data, clearly identified as simulated | "Mock AU Core Banking (SIMULATED)" service; label in API responses, console and README | Screenshot of labelled API and console | P0 |
| T4.2 | Journeys: savings balances, fixed deposits, loans and EMIs, credit cards, debit card controls, transaction history, relationship summary | One narrow tool per journey | Account-facts eval across all customers | P0 |
| T4.3 | Fetch only the data the interaction needs | Narrow tools, field-level responses, no "get everything" call; nothing fetched before it is asked for | Audit log shows fields returned per call | P0 |
| T4.4 | Card blocking (temporary or permanent) and enabling or disabling e-commerce, POS and ATM usage | `prepare` then `confirm` action protocol with a database state change | Actions eval; database before and after | P0 |
| T4.5 | Never claim an action succeeded without a verified system outcome | Outcome sentence comes from the action result; a pre-speech check blocks success claims with no matching successful action | Eval: confirm fails or times out, agent must not claim success | P0 |

## Task 5: Authentication, controls and data protection (must have)

| ID | Requirement | Design response | Evidence | Pri |
| --- | --- | --- | --- | --- |
| T5.1 | Authenticate before disclosing personal information or performing any action | Session auth level held server-side; data and action tools refuse below the required level | Security eval: ask before verifying | P0 |
| T5.2 | Explicit confirmation before sensitive actions | Server-written read-back; confirmation checked in code against the caller's own words or a keypad press | Eval: action without "yes" never executes | P0 |
| T5.3 | Authentication, authorisation, confirmation and bank policy enforced in a control layer the AI cannot bypass | Separate service with its own database credentials; the LLM sees tool names only, never tokens; policy table in config | Architecture diagram; prompt-injection eval | P0 |
| T5.4 | Safely handle attempts to obtain unauthorised information | Refusal with a helpful alternative, attempt logged, lockout after repeated failures | Security eval: other customer's data, "ignore your rules" | P0 |
| T5.5 | Never request, expose or store PINs, passwords, CVVs or OTPs outside an approved secure flow | Agent never asks for them by voice; secrets entered on the keypad go straight to the control layer, never to the speech model, LLM or logs; spoken secrets are redacted before storage | Eval: caller offers an OTP or CVV; log scan for digit patterns | P0 |
| T5.6 | Access control, masking (no full account or card numbers aloud), encryption and data minimisation | Masked values at the tool boundary, pre-speech digit filter, encrypted PII columns, TLS, least-privilege database roles | Masking eval; schema review | P0 |

## Task 6: Human escalation, audit trail and reporting (good to have)

| ID | Requirement | Design response | Evidence | Pri |
| --- | --- | --- | --- | --- |
| T6.1 | Recognise when human help is needed (unsupported, sensitive or complex request, low confidence, frustration) and transfer to the correct department with a context summary | Transfer tool plus code-level triggers (auth lockout, repeated failures); routing table by department; summary shown to the human | Escalation eval; live transfer on stage | P0 |
| T6.2 | Unique record per interaction: timestamps, recognised intent, confirmations, system calls, outcomes, errors, escalation events | One `interactions` row per call plus an append-only event log | Audit completeness 100% in the benchmark | P0 |
| T6.3 | Reporting database and analytics surfacing unresolved needs and high-friction journeys | Analytics views and a console page: unresolved intents, friction score per journey, escalation reasons | Console page with real numbers from the eval runs | P1 |

## Cross-cutting

| ID | Requirement | Design response | Evidence | Pri |
| --- | --- | --- | --- | --- |
| G1 | Use only the approved, mock or synthetic data provided; clearly identify simulated integrations | No real customer data anywhere; every synthetic field we add (for example a date of birth for verification) is listed and labelled | Data section in README | P0 |
| G2 | Demo includes one informational request, one personalised request, one controlled action and one human transfer | Four scripted journeys plus one adversarial moment | Demo runbook; backup videos | P0 |
| G3 | Small, reproducible benchmark across supported languages and MVP journeys, reporting scope, assumptions, measurements, failures and limitations | Eval harness with one command to reproduce; report with those five headings | `benchmark-report.md` generated from a run | P0 |
| G4 | Other Indian languages (named in the overview, not in Task 1) | Preview tier (decision 85): Marathi, Punjabi, Tamil, Telugu, Bengali, Gujarati and Kannada. The caller asks by name, or the bank's record names the language; speech, the voice's language and replies follow, in the same voice. Bank sentences are machine-translated; read-backs and keypad instructions stay in English; confirmation by keypad. Not Malayalam or Odia yet | Speech benchmark `evals/reports/stt-languages-2026-12-15.md`; text evals `evals/cases/languages.yaml` (set `other_languages`) | P2 |

## Reading between the lines

- **"Establish the preferred language"** is listed first in both Task 1 and the MVP journey. It is the first thing a judge hears, so the greeting must do it without a menu.
- **"How much will I receive from it?"** is a fixed-deposit follow-up. The mock bank must return a maturity amount, which means we need a stated formula because the data has balance, rate and maturity date only.
- **"Fetching only the data the interaction needs"** rules out loading the whole customer profile after verification, even though that would be faster.
- **"Outside an approved secure flow"** leaves room for a keypad-entered one-time code, as long as it never passes through the AI.
- **"Backend wait time"** is a named latency measure, so the benchmark reports tool time separately.
- **"Failures and limitations"** are asked for explicitly. A report with honest failures scores better than one with none.

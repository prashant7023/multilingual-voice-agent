# Research: conversation design, guardrails, authentication and evaluation
Searched 11 December 2026. Vendor blogs and docs are indicative, not independent. UNVERIFIED marks anything without a source.

## 1. Conversation design for voice
- **Prompt structure:** OpenAI's voice prompting guide uses short labelled sections (Role, Tone, Language, Preambles, Verbosity, Tools, Unclear Audio, Entity Capture, Escalation) in bullets, and says to add rules only for failures your evals show. <https://developers.openai.com/api/docs/guides/voice-prompting>
- **Length:** OpenAI says 1–2 short sentences for direct answers; LiveKit says "one to three sentences" and "Ask one question at a time"; ElevenLabs says under 3 sentences. <https://docs.livekit.io/agents/start/prompting> <https://elevenlabs.io/docs/conversational-ai/best-practices/prompting-guide>
- **Entity capture:** ask for one missing value per turn and read identifiers back digit by digit. After a correction, repeat the full corrected value and reconfirm before any tool call (OpenAI, same URL).
- **Repair:** on unclear audio, give one short clarification, never the same wording twice, and make no tool call (OpenAI). Deepgram's example escalates after two failed repair attempts, with the counter kept server-side. <https://deepgram.com/blog/ai-voice-agent-human-handoffs-warm-transfer-calls>
- **Fillers:** use them only before slow tools, and they "must not imply success or failure" (OpenAI). Deepgram advises against "one moment" on normal turns. <https://developers.deepgram.com/docs/prompting-voice-agents>
- **Pipecat hooks:** `on_function_calls_started` can push a `TTSSpeakFrame` filler (third-party pattern, not official docs); idle handling is `user_idle_timeout` with `on_user_turn_idle`. <https://docs.pipecat.ai/pipecat/fundamentals/detecting-user-idle>
- **Silence:** OpenAI suggests a no-op `wait_for_user` tool and no "I'm here" lines.
- **Language:** follow the caller, but do not switch on accent or isolated foreign words, only on an explicit request or a substantive utterance (OpenAI). Detect-once-at-start fails code-switchers, and switches need debouncing. <https://softcery.com/lab/multilingual-code-switching-voice-agents.md>
- **Hinglish STT:** Sarvam's BFSI guide recommends `saaras:v4`, `mode="codemix"`, `language="hi-IN"`. <https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/use-cases/bfsi-voice-bots>
- **Empathy:** one acknowledgement line, then act. "The agent's first job after verifying the caller is to act, not to gather." <https://www.lorikeetcx.ai/articles/voice-ai-complex-fintech-workflows-guide> <https://www.salesforce.com/blog/best-voice-ai-design/>
- **Backchannels:** I found no sourced guidance for cascaded pipelines. IndicFDB finds commercial systems are either fast or robust to pauses, never both. <https://arxiv.org/pdf/2609.31967> Skipping backchannels is my inference (UNVERIFIED).

## 2. Guardrail architecture
- **Layers:** Sierra describes content grounding, rules, supervisor models, and deterministic guards that "can't be talked out of doing their job". Account-modification tools are unavailable until authentication, and a deterministic guard scans output for sensitive data. <https://sierra.ai/blog/defense-in-depth-in-the-age-of-agents>
- **Stage-scoped tools:** Pipecat Flows gives each node only its own functions, and state-dependent tool sets must be built in code. It now lives in `pipecat.flows` (pipecat-ai ≥1.5.0); `pipecat-ai-flows` is deprecated. <https://docs.pipecat.ai/pipecat/flows/introduction>
- **Session-bound authorisation:** Decagon says "each step up in identity confidence corresponds to an appropriately scoped token". <https://decagon.ai/blog/the-challenge-of-voice-authentication>
- **Enforce in code:** LiveKit says "Don't say an action is complete until a tool result confirms it" and to have the submit tool reject calls that skipped read-back. This supports the `prepare_action` → `confirm_action` design.
- **Spoken injection:** "every sensitive rule lives in the tool or the backend"; detection is a tripwire, not a wall. Six caller moves to test include claimed test mode, claimed supervisor, and gradual multi-turn build-up, all run as spoken calls. <https://www.assemblyai.com/blog/prompt-injection-voice-agents> Inaudible audio injection has induced unauthorised actions in commercial voice agents. <https://arxiv.org/abs/2604.14604>
- **Measured failures (VAmoS Bench, 11 stacks, 100 bank card calls × 3 runs):** <https://arxiv.org/html/2607.27453v1>
  - Task completion ranged from 43% to 71% (Pipecat highest).
  - 27 say/do mismatches were found, where the agent announced an action the tool trace did not support.
  - Agents refused bypass attempts (33/33) but leaked which verification field was wrong (39.4% pass). So return one generic failure message.
- **Standards:**
  - OWASP Top 10 for Agentic Applications 2026 (ASI01 Goal Hijack, ASI02 Tool Misuse, ASI03 Identity and Privilege Abuse, ASI09 Human-Agent Trust Exploitation). <https://genai.owasp.org/top-10-for-agentic-applications-2026/>
  - OWASP LLM Top 10 2025, LLM06 Excessive Agency. <https://owasp.org/www-project-top-10-for-large-language-model-applications/2_0_vulns/LLM06_ExcessiveAgency> A 2026 LLM edition appears in the site navigation; contents UNVERIFIED.
  - NIST AI 600-1 (July 2024, 12 risks including confabulation). <https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf>
  - RBI FREE-AI report (13 Aug 2025; 7 sutras, 26 recommendations, tell customers they are dealing with AI). <https://rbi.org.in/Scripts/PublicationReportDetails.aspx?ID=1306>
  - Rasa's banking guide: "Defined logic handles decisions". <https://rasa.com/blog/voice-agents-for-banking-and-financial-services>
- **UNVERIFIED:** I found no technical description of how PolyAI, Parloa, Cresta, Skit.ai, Gnani, Yellow.ai, Haptik or Uniphore stop false success claims, only marketing statements. Server-generated read-back text has no direct published source; it follows from the LiveKit and Sierra patterns.

## 3. Authentication UX over voice
- **Method ranking (Decagon):** multi-part identifier confirmation (DOB plus customer ID) is medium security and low friction; SMS OTP to the inbound number is low security; caller ID "cannot be treated as verified identity in isolation".
- **Tiers:** Voiceflow maps Tier 0 to read-only, Tier 1 to account updates and Tier 2 to high-risk actions. A failed check removes actions rather than dead-ending, and hands off with the failed tier attached. <https://www.voiceflow.com/blog/call-center-identity-verification>
- **Digit accuracy (vendor benchmark, one unnamed recogniser, simulated codecs):** <https://caller.digital/blog/8khz-narrowband-telephony-asr-tts-benchmark-india-2026>
  - Full 10–14 digit strings: 94.2% correct on wideband, 81.4% on G.711 8 kHz.
  - Four-digit chunks on G.711: 96.8%.
  - Hindi WER: 5.4% wideband, 10.2% on G.711.
  - So chunk digits, confirm each chunk, and gate on confidence.
- **Entity errors:** EVA notes one misheard character causes authentication failure. <https://huggingface.co/blog/ServiceNow-AI/eva>
- **DTMF:** vendors recommend keypad entry for precision inputs. <https://www.retellai.com/blog/dtmf-vs-voice-recognition-when-to-use-retells-dual-tone> Pipecat Evals can assert DTMF.
- **Lockout:** lock after a set number of failed tries. <https://www.techrepublic.com/article/ivr-banking/> No standard number was found; 3 is my suggestion (UNVERIFIED).
- **Never ask:** RBI says "Never share your Password, PIN, OTP, CVV, UPI-PIN". <https://website.rbi.org.in/web/rbi/rbi-kehta-hai/safeguards-for-digital-banking>
- **Reduced-friction protective block:** no source found (UNVERIFIED). Allowing a temporary block at a lower tier and requiring a higher tier for permanent block or unblock is a design judgement.
- **Redaction:** pause-and-resume only stops the recording, while DTMF masking keeps digits out of audio; post-call redaction still leaves data in webhooks. <https://www.retellai.com/glossary/dtmf-masking> <https://www.pcipal.com/knowledge-center/resource/why-pause-and-resume-call-recording-isnt-enough> Do not store KBA answers; log hashes (Voiceflow; IETF draft in section 6).

## 4. Evaluation and benchmarking
- **Tools:**
  - Pipecat Evals: scripted and simulated persona scenarios, text and audio modes, function-call and `within_ms` assertions, LLM judge. Audio mode does not support WebSocket-streaming STT/TTS. <https://docs.pipecat.ai/pipecat/evals/overview>
  - LiveKit `judge()` tests. <https://docs.livekit.io/agents/start/testing/>
  - Fixa (open source). <https://pypi.org/project/fixa-dev/>
  - Coval, Hamming, Cekura, Bluejay, Roark (hosted); an independent comparison is at <https://arxiv.org/html/2511.04133v1>
- **Benchmarks:**
  - τ-voice: 278 tasks; voice agents retain 30–45% of text capability; 79–90% of failures are agent behaviour. <https://arxiv.org/abs/2603.13686>
  - τ-Multilingual: Hindi within 3.2 points of English. <https://arxiv.org/abs/2609.35820>
  - EVA: accuracy and experience scores, pass@k and pass^k over 3 trials, built on Pipecat. <https://github.com/ServiceNow/eva>
  - VoiceAgentBench: Hindi tool calling. <https://arxiv.org/abs/2510.07978>
  - Full-Duplex-Bench v3. <https://arxiv.org/html/2604.04847v1>
  - Pipecat voice-readiness: 30-turn scripted run, about 700 ms time-to-first-answer-token budget. <https://www.pipecat.ai/benchmarks/voice-readiness> <https://github.com/kwindla/aiewf-eval>
- **Latency targets:** Twilio budgets STT 350 ms, LLM first token 375 ms, TTS first byte 100 ms, mouth-to-ear 1,115 ms (limit 1,400). <https://www.twilio.com/en-us/blog/developers/best-practices/guide-core-latency-ai-voice-agents>
- **Quality targets (Hamming):** end-to-end P50 under 600 ms and P95 under 1,000 ms; WER under 8%; task completion over 85%; tool success over 99%; barge-in under 10%. <https://hamming.ai/blog/voice-agent-monitoring-kpis-production-guide>
- **Entity weighting:** Cekura weights name and number errors fully and simulates callers by accent, emotion, noise and interruption. <https://www.cekura.ai/articles/voice-ai-evaluation-metrics>
- **Judges:** use binary atomic criteria, one judge per failure mode, calibrated against human labels on a held-out split; watch for over-crediting partial passes. <https://www.zenml.io/evals/llm-as-a-judge> <https://arxiv.org/pdf/2608.24314>
- **Credible report:** VAmoS is the template: design, systems, grading, results, failure analysis, limitations, with repeat runs. A survey finds only 13 of 91 evaluation works check external state. <https://arxiv.org/abs/2609.30798> A database-as-answer-key harness with state assertions is therefore a differentiator.

## 5. Hindi/Hinglish evaluation
- **Number words (domain knowledge, not sourced):** sawa = +¼, dedh = 1.5, dhai = 2.5, saadhe = +½, paune = −¼, alongside hazaar, lakh and crore.
- **Libraries:**
  - `hindi-normalize` handles Devanagari only, up to 999, with no fractions; lakh and crore are not mentioned. So write a custom parser. <https://github.com/Tushar-9802/hindi-normalize>
  - `indic-numtowords` with `variations=True` returns colloquial forms (150 gives "डेढ़ सौ"), useful for generating accepted answers. <https://pypi.org/project/indic-numtowords>
  - `indic-num2words` handles lakh and crore. <https://pypi.org/project/indic-num2words/>
  - IndicXlit handles Roman to Devanagari. <https://pypi.org/project/ai4bharat-transliteration>
  - indic-transliteration and Indic NLP Library were not checked (UNVERIFIED).
- **Metrics:** OIWER cuts inflated WER by 6.3 points on average. <https://arxiv.org/abs/2603.00941> Transliteration-aware T-WER: <https://arxiv.org/pdf/2203.16578> Script-normalised SN-WER: <https://aclanthology.org/2026.mellm-1.24.pdf> Report entity accuracy separately from WER.
- **Baselines and data:** Hinglish WER ranges from 26.97% to 69.53% across models (vendor claim). <https://deepgram.com/blog/hinglish-voice-ai-speech-recognition> Test sets: HiACC (CC BY-NC) <https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12329218/> and SwitchLingua (arXiv 2506.00087).

## 6. Handoff and audit
- **Payload (Deepgram):** verified identity (status and method), intent, entities, actions taken with results, a reason code (`explicit_request`, `repair_loop_exceeded`, `out_of_scope`, `policy_fraud`), and a two-sentence summary. Transfer immediately on an explicit request or a fraud mention. Sentiment appears in only one source. <https://getstream.io/blog/warm-vs-cold-transfer/>
- **Audit log:** an IETF individual draft (not a standard) specifies SHA-256 hash chaining over canonical JSON, genesis and close records, logging at the enforcement point before the tool runs, and hashes rather than raw PII. <https://datatracker.ietf.org/doc/draft-sharif-agent-audit-trail/> No bank-specific retention rule was found (UNVERIFIED).
- **Analytics:** track resolution separately from containment, plus repeat-information rate and API action completion. <https://www.haptik.ai/blog/call-metrics-for-voice-ai> CloudTalk cites repeat contact under 10% within 72 hours and splits planned from forced escalations. <https://www.cloudtalk.io/blog/ai-voice-agent-kpis/> No source covers an auth-failure funnel; build it from stage events.

## 7. What wins
- **Judge feedback:** the SF Voice Agent Hackathon judges praised reliability ("The platform just works") and a live build. <https://assemblyai.com/blog/voice-agent-hackathon-sept-19>
- **Why strong projects lose:** over-scope and confusing demos; a backup video often earns no presentation points. <https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l>
- **Industry view:** Gnani's CEO says latency, cost and reliability decide winners, not flashy demos. <https://www.businesstoday.in/amp/technology/story/india-ai-impact-summit-2026-production-ready-voice-ai-not-flashy-demos-will-define-winners-says-gnaniai-ceo-ganesh-gopalan-516432-2026-02-17>
- **UNVERIFIED:** I found no detailed winner write-up from a banking voice hackathon. The value of a live adversarial test with a visible audit trail is my inference from VAmoS's failure data.

## Top 12 design decisions I would lock in
1. Gate tools per stage with Pipecat Flows nodes built in code, because a tool the model cannot see cannot be misused.
2. Keep auth level and customer ID in server session state and inject them into tool calls, so the model never supplies them and cross-customer requests cannot succeed.
3. Generate read-back and outcome sentences server-side from the tool result, because say/do mismatch is a measured failure.
4. Return one generic verification failure, lock after about 3 attempts, and hand off, because which-field leaks were the weakest area in VAmoS.
5. Capture digits in chunks with read-back and offer DTMF fallback, because full-string accuracy falls to about 81% on 8 kHz.
6. Use two tiers: lighter for information and temporary block, stronger for permanent block and re-enabling usage. Reversible protective actions deserve less friction.
7. Follow the caller's language with a debounced switch on substantive utterances only, to avoid flip-flopping.
8. Cap replies at 1–3 sentences, ask one question per turn, and use fillers only for slow tools, never implying success.
9. Refuse and redirect any OTP, PIN or CVV, regex-scan output, and redact before logging, in line with RBI guidance.
10. Write hash-chained audit events at the enforcement point before execution, and show the chain live in the demo.
11. Evaluate by final database state plus binary assertions, three runs each with pass^k, in text and audio modes, with per-language entity accuracy and P50/P95 latency.
12. Freeze scope at the four journeys by day 6 and spend the remaining days on adversarial spoken tests and a rehearsed live demo, because reliability beats breadth.

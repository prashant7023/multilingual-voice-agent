# Research: choosing the LLM and the knowledge-base strategy
Searched 11 December 2026. Pages were read through a summarising fetch tool, so spot-check any number before quoting it. No latency figure here was measured from Mumbai. UNVERIFIED marks anything without a source.

**Bottom line:** the draft's facts about GPT-5.6 Luna mostly check out, but the two Pipecat benchmarks show it making tool-call errors about twice as often as Claude Haiku 5.5. I rank Haiku 5.5 (thinking off) primary and GPT-5.6 Luna (reasoning none) on Bedrock's India profile as backup. No model has published evidence of meeting all four requirements, and nothing I found measures latency from Mumbai, so a short bake-off from ap-south-1 should confirm the order.

Caveats on method: I read pages through a summarising fetch tool, so spot-check any number you will quote. I am an Anthropic model, so weigh the ranking on the cited figures. Sources are numbered [n] and listed at the end.

## 1. Draft claims verified

- **GPT-5.6 Luna exists and the price is right:** $0.20 in / $1.20 out / $0.02 cached [7][9]. It launched on Bedrock on 13 Jul 2026 and is not on OpenAI's deprecation list [10][11].
- **It is no longer the newest Luna:** GPT-6 Luna shipped 22 Sep 2026 at $0.10 / $0.50 / $0.01 [8][13].
- **Reasoning effort:** none, low, medium (default), high, xhigh, max [7]. "None" is the lowest-latency setting; Pipecat sends the lowest effort by default [32].
- **LiveKit figure is stale but close:** the live board now shows 374 ms p50 / 577 ms p95 for GPT-5.6 Luna, not 407 ms [1]. Conditions: ~3.5K-token prompt, 5 tools, 128 max tokens, via LiveKit Inference. Region and reasoning setting are not stated (UNVERIFIED that it is reasoning-off).
- **Bedrock, including India:** confirmed. The profile `in.openai.gpt-5.6-luna` routes only between Mumbai and Hyderabad, at $0.22 / $1.32 [11][12]. Standard tier only.
- **Gemma 4 31B at 209 ms:** confirmed, with a p95 of 819 ms [1].
- **"Gemini 3.5 Flash-Lite is slower":** mixed. It is no longer on LiveKit's board, which lists only four models [1]. Pipecat's eval has it at 617 ms against Luna's 708 ms [2]; PhoneBench Alpha 1 has it at 1,190 ms against 786 ms [5].
- **What the voice benchmarks show:** in Pipecat/Daily's 30-turn eval (tools, instructions, KB grounding; Oct 2026 refresh), GPT-5.6 Luna (none) passes 84.4% of turns with 11.0% tool-error turns, near the bottom [2]. The top rows are Gemini 3.7 Flash (low) and Claude Sonnet 5.5 (low) at 99.9%, both around 820–840 ms [2].
- **Nothing hosted is both accurate and under 500 ms:** the fastest hosted rows above 94% are Gemma 4 31B (497 ms, 96.4%) and Haiku 5.5 thinking-off (556 ms, 94.7%) [2]. Pipecat treats ~700 ms as the voice budget [3].

## 2. Candidate comparison

Latency is p50 / p95 in ms. "Pipecat eval" is time to first answer token on the 30-turn test [2]; "Aug" rows are the older run [3]. Prices are USD per 1M tokens, in / out / cached.

| Model (setting) | First-token latency | Price | Tool calling | Hindi | Hosting |
|---|---|---|---|---|---|
| GPT-5.6 Luna (none) | LiveKit 374 / 577 [1]; Pipecat eval 708 / 1,198 [2] | 0.20 / 1.20 / 0.02 [7] | 84.4% pass, 11.0% tool errors [2]; PhoneBench 69.5, 10.2% tool-call failures [4] | 52.9 on MTVA-Bench Hindi (GPT-5.6 Sol 67.0, Gemini 3.6 Flash 58.7) [6] | OpenAI; Bedrock with India profile [11][12] |
| GPT-6 Luna | 740 non-reasoning (Artificial Analysis) [42]; Pipecat eval at low: 917 / 1,439 [2] | 0.10 / 0.50 / 0.01 [8] | Low: 91.8%. None: 0 of 30 conversations completed, cause not stated [2] | UNVERIFIED | OpenAI; Bedrock global profile only from ap-south-1 [13] |
| Claude Haiku 5.5 (thinking off) | Pipecat eval 556 / 819; with low thinking 651 / 1,563 [2] | 0.10 / 0.50 / 0.01 for prompts ≤100K tokens [14] | 94.7%, 3.7% tool errors (low thinking: 97.2%) [2]; PhoneBench 66.3, 4.9% failures, 11.4% major-error turns [4] | UNVERIFIED (not in MTVA-Bench) | Anthropic; Bedrock global profile from ap-south-1, no India profile [18] |
| Claude Sonnet 5.5 (low) | 838 / 2,140 [2] | 2 / 10 / 0.10 [14] | 99.9% [2]; PhoneBench 80.3, 1.6% failures (lowest) [4] | UNVERIFIED | Anthropic, Bedrock [15] |
| Claude Haiku 4.5 | Aug 637 / 1,615 [3] | 1 / 5 / 0.10 [14] | Aug 98.0% [3]; PhoneBench Alpha 1 67.8 [5] | UNVERIFIED | Still offered [15] |
| Gemini 3.6 Flash (minimal) | LiveKit 761 / 1,359 [1]; Pipecat eval 808 / 1,078 [2] | 0.75 / 3.75 / 0.075 to 31 Dec 2026, then double [20] | 95.1% [2]; PhoneBench 73.9, 3.5% failures [4] | 58.7 on MTVA-Bench Hindi [6] | Google only; Mumbai region UNVERIFIED |
| Gemini 3.5 Flash-Lite (minimal) | 617 / 1,145 [2] | 0.30 / 2.50 / 0.03 [20] | 94.3% in Oct, 68.6% in Aug [2][3]; PhoneBench Alpha 1 57.8 [5] | UNVERIFIED | Google |
| Gemma 4 31B (thinking off) | LiveKit 209 / 819 [1]; Baseten 497 / 629 [2] | Host-dependent, UNVERIFIED | 96.4% [2]; PhoneBench 56.9, 24.5% major-error turns [4] | UNVERIFIED | LiveKit Inference, Baseten, Sarvam [1][2][23]; not on Groq [21] |
| Qwen3.8-27B (thinking off) | Baseten 649 / 801 [2] | Groq preview 0.80 / 4.00 [21] | 96.0% [2]; PhoneBench 71.4 [4] | Poor: Latin script in 43 of 60 Hindi calls [6] | Groq, Cerebras, Baseten [21][22] |
| GPT-OSS-120B | Groq 98 / 217 (Aug) [3] | Groq 0.33 / 0.71 [21] | Aug 86.3% [3]; Groq rows since removed [2] | UNVERIFIED | Groq, Cerebras [21][22] |
| Sarvam-105B | None published | ₹10 / ₹25 / ₹0.25 intro; changelog says ₹29.28 / ₹73.2 / ₹10.98 (conflict) [24][25] | OpenAI-style tools; no independent eval found | Vendor claim only, no scores [23] | Sarvam API, 60 RPM pay-as-you-go [24] |
| Amazon Nova 2 Lite | UNVERIFIED | UNVERIFIED | No text row in Pipecat's Oct table [2] | UNVERIFIED | Bedrock, ap-south-1 listed [27] |
| GPT-4.1 | LiveKit 449 / 756 [1]; Pipecat eval 743 / 1,086 [2] | 2 / 8 / 0.50 [9] | 95.9% [2]; PhoneBench 63.3 [4] | Not tested | Shuts down 14 Jan 2027 [10] |

- **Retired OpenAI small models:** GPT-5-mini and GPT-5-nano shut down today (11 Dec 2026); GPT-4.1-mini goes 14 Jan 2027 and GPT-5.4-nano 1 Apr 2027 [10].
- **Indian models:** Sarvam-30B and Sarvam-M are deprecated, leaving Sarvam-105B as the only Sarvam chat model [25]. Krutrim-2 is a 12B model from 2025 with no function-calling evidence, and the company has shifted to cloud services [26]. Neither is proven for tool-calling voice.
- **Not checked:** SambaNova, Fireworks, Together (UNVERIFIED).

## 3. Latency engineering

- **Prompt caching, measured effect:** a 2026 study found time to first token down 13–31%, and down 60% at 50K tokens on GPT-4o (4,290 ms to 1,699 ms). Caching only the system prompt was the most consistent strategy; timestamps or session IDs in the prefix, or changed tool definitions, break it [29].
- **Anthropic:** add `cache_control`. Minimum is 512 tokens on Haiku 5.5 and Sonnet 5.5 (4,096 on Haiku 4.5). Lifetime is 5 minutes, refreshed on each hit, or 1 hour. Order is tools, then system, then messages, so a tool change invalidates everything. A `max_tokens: 0` non-streaming request pre-warms the cache [16]. Cache reads do not count toward input rate limits [19]. Bedrock needs explicit breakpoints [18].
- **OpenAI:** automatic at 1,024 tokens or more; GPT-5.6+ caches live at least 30 minutes (12 hours optional on Responses); writes cost 1.25× [30]. On Bedrock, 5.6 Luna supports explicit caching on the Responses API only [11].
- **Fast tiers:** OpenAI Fast mode costs 2× and claims faster, steadier generation, with no published first-token figure [9][31]. It is not available for Luna on Bedrock [11][13], and Anthropic's fast mode does not cover Haiku or Sonnet [14].
- **Short max_tokens:** trims total time, not first-token time. On OpenAI the cap also covers reasoning tokens [31a].
- **Mumbai endpoints:** GPT-5.6 Luna has in-country inference [12]; Haiku 5.5 from Mumbai is global routing [18]. No first-token figures from India are published (UNVERIFIED).
- **Connection reuse:** Pipecat's `OpenAIResponsesLLMService` holds a WebSocket and sends only incremental context; no figure is given [32].
- **Speculative generation:** LiveKit starts the LLM on a pre-final transcript and reports `preemptive_lead_time` per turn [36]. I found no published saving and no Pipecat-native equivalent (UNVERIFIED).

## 4. Two-model patterns

- **Background model: yes.** Post-call summarising, intent tagging and scoring are off the latency path and can use batch pricing at 50% off [9][14]. The benchmark authors themselves use frontier models as judges (Opus 5.5 in Pipecat's eval, Opus 5 in MTVA-Bench) [2][6].
- **Best-value judge:** Claude Sonnet 5.5, at $1 / $5 on batch, has the strongest accuracy evidence of the mid-priced models [2][4][14]. Gemini 3.7 Flash (low) is the cross-vendor alternative at $0.75 / $3.75 until 31 Dec 2026 [2][43].
- **Guard before speech:** the community `pipecat-guardrails` `OutputGuardProcessor` checks each sentence between LLM and text-to-speech; its full-reply mode adds latency [37]. Uniphore describes running guards in parallel and buffering the answer until they pass [37a].
- **No zero-latency grounding check exists in published form:** I found no example that validates numbers against tool results in a parallel branch. A deterministic per-sentence check (every figure in the sentence must appear in this turn's tool output) is my suggestion, not a sourced pattern.

## 5. Knowledge-base strategy

- **(d) Rates table behind a tool:** the best fit for the "numbers only from tools" rule, since lookups are deterministic. It costs a second LLM pass on rate questions.
- **(a) Whole KB in a cached prompt:** Anthropic's guidance is to skip retrieval below 200K tokens [38]. It keeps one LLM pass and has no retrieval misses, but first-token time still grows with prompt size [29]. No current figures exist for a 40K-token prompt on these models (UNVERIFIED), and Haiku 5.5 pricing jumps 5× above 100K tokens [14].
- **(b) and (c) Retrieval:** contextual embeddings plus BM25 cut retrieval failures 49%, and 67% with a reranker [38]. A remote vector query can add 50–300 ms [44], so keep the index in-process; four documents do not need a vector database.
- **Embeddings for Hindi/Hinglish:** I found no benchmark of romanised Hinglish queries against English documents on current commercial models (UNVERIFIED). Code-mixed text aligns poorly in standard multilingual encoders [39]. `multilingual-e5-large-instruct` is the best public model on the multilingual MTEB benchmark, and BGE-M3 is evaluated on Hindi-BEIR [39a][39b]. Having the LLM write the search query in English sidesteps the problem.

## 6. Reliability

- **Anthropic rate limits:** Start tier gives Haiku 5.5 4,000 requests/min, 2M input and 400K output tokens/min, with a $500 monthly cap. New organisations may begin in a lower "Evaluation" tier, and ramp limits penalise sudden bursts [19].
- **OpenAI rate limits:** Build tier gives both Lunas 5,000 requests/min and 2M tokens/min [7][8].
- **Bedrock quotas:** new accounts may get reduced quotas, and users report an applied quota of zero [40]. OpenAI models count each output token as 10 against quota [11]. Check Service Quotas on day one.
- **Outages and spikes:** OpenAI had multi-component error incidents on 17 Sep and 23–25 Jul 2026, with 99.93% reported API uptime [41]. I found no Anthropic incident data (UNVERIFIED). Worst-case first-token times in Pipecat's eval were 2.7 s for Haiku 5.5 (off), 4.5 s for GPT-5.6 Luna and 33 s for Gemma 4 on Baseten [2].
- **Failover in Pipecat:** `LLMSwitcher(llms=[primary, backup], strategy_type=ServiceSwitcherStrategyFailover)`. Tools and function handlers are shared through one `LLMContext`, so prompts do not change [34][35]. The docs show failover only with a speech-to-text example, so test it with LLMs.
- **Failover does not catch slowness:** it fires on errors that disable the service and does not restore the primary automatically [35]. Pair it with `retry_on_timeout` and a `retry_timeout_secs` below the 5.0 s default [32][33].
- **Gateways:** LiteLLM or OpenRouter add a network hop. Bedrock can serve both picks under one credential but is a single-cloud dependency.

## Recommendation

1. **Primary: Claude Haiku 5.5, thinking disabled.** In the one benchmark run on Pipecat with both models, it is faster than GPT-5.6 Luna at p50 and p95 with about a third of the tool-error rate, at half the price [2][14]. Risks: PhoneBench ranks it slightly below Luna overall (66.3 against 69.5) [4], its Hindi is unmeasured, and it has no in-India hosting.
2. **Backup: GPT-5.6 Luna, reasoning none, via `in.openai.gpt-5.6-luna` from ap-south-1.** It has the best LiveKit latency and is the only in-country option [1][12]. Make it primary if in-India processing is mandatory, or if it beats Haiku by 150 ms or more from Mumbai and passes your tool-call tests.
3. **Background and judge: Claude Sonnet 5.5 on batch.**
4. **Experiments only:** GPT-6 Luna (the reasoning-none run did not complete in Pipecat's eval) and Gemma 4 31B (24.5% major-error turns on PhoneBench) [2][4].
5. **Avoid Qwen3.8 for Hindi:** it writes romanised output that a Hindi voice cannot speak properly [6].

**Primary parameters (Pipecat `AnthropicLLMService.Settings`):**

- `model="claude-haiku-5-5"`, or `global.anthropic.claude-haiku-5-5` on Bedrock
- `thinking=AnthropicThinkingConfig(type="disabled")` and `effort="low"`
- `max_tokens` around 150–200, streaming on
- `enable_prompt_caching=True` and `system_prompt_cache_ttl="1h"`
- `retry_on_timeout=True` with `retry_timeout_secs` around 1.5–2
- Keep tool definitions fixed and ordered, put per-call data after the cached prefix, and pre-warm with a `max_tokens=0` request at call setup [16][17][33].

**Knowledge-base strategy:** put all rates in a structured table behind a tool. Put the three narrative documents in the cached system prompt if they fit in about 30–40K tokens and first-token time from Mumbai stays in budget. Otherwise retrieve in-process with BM25 plus BGE-M3, no reranker, using an English query written by the LLM and injected before the LLM call.

## Sources

[1] https://livekit.com/benchmarks/latency
[2] https://github.com/kwindla/aiewf-eval
[3] https://www.pipecat.ai/benchmarks/voice-readiness
[4] https://www.pipecat.ai/benchmarks/phonebench-alpha-2
[5] https://www.pipecat.ai/benchmarks/phonebench-alpha-1
[6] https://arxiv.org/html/2609.20152
[7] https://developers.openai.com/api/docs/models/gpt-5.6-luna
[8] https://developers.openai.com/api/docs/models/gpt-6-luna
[9] https://developers.openai.com/api/docs/pricing
[10] https://developers.openai.com/api/docs/deprecations
[11] https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-openai-gpt-56-luna.html
[12] https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-bedrock-openai-india-v1/
[13] https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-openai-gpt-6-luna.html
[14] https://platform.claude.com/docs/en/about-claude/pricing
[15] https://platform.claude.com/docs/en/about-claude/models/overview
[16] https://platform.claude.com/docs/en/build-with-claude/prompt-caching
[17] https://platform.claude.com/docs/en/build-with-claude/thinking
[18] https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html
[19] https://platform.claude.com/docs/en/api/rate-limits
[20] https://aistudio.google.com/docs/pricing
[21] https://console.groq.com/docs/models
[22] https://inference-docs.cerebras.ai/models/overview
[23] https://docs.sarvam.ai/api/getting-started/models
[24] https://docs.sarvam.ai/api/getting-started/pricing
[25] https://docs.sarvam.ai/changelog/2026/8/18
[26] https://ai-labs.olakrutrim.com/models/Krutrim-LLM-2 and https://techcrunch.com/2026/05/05/indias-first-genai-unicorn-shifts-to-cloud-services-as-ai-model-ambitions-face-reality/
[27] https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html
[29] https://arxiv.org/html/2601.06007v2
[30] https://developers.openai.com/api/docs/guides/prompt-caching
[31] https://developers.openai.com/api/docs/guides/priority-processing
[31a] https://developers.openai.com/api/docs/guides/latency-optimization
[32] https://docs.pipecat.ai/api-reference/server/services/llm/openai-responses
[33] https://docs.pipecat.ai/api-reference/server/services/llm/anthropic
[34] https://docs.pipecat.ai/api-reference/server/utilities/service-switchers/llm-switcher
[35] https://docs.pipecat.ai/api-reference/server/utilities/service-switchers/service-switcher
[36] https://docs.livekit.io/agents/build/audio/
[37] https://docs.pipecat.ai/api-reference/server/extensions/pipecat-guardrails
[37a] https://www.uniphore.com/blog/multi-layer-guardrails-for-voice-agents/
[38] https://www.anthropic.com/news/contextual-retrieval
[39] https://arxiv.org/html/2603.19771v1
[39a] https://arxiv.org/html/2502.13595v4
[39b] https://arxiv.org/pdf/2408.09437
[40] https://docs.aws.amazon.com/bedrock/latest/userguide/quotas.html and https://repost.aws/questions/QUf16LkLwNS2yRbKVufdu6FA/new-account-stuck-at-0-tpm-rpm-for-all-bedrock-models-despite-aws-default-showing-5-000-000-tpm-provisioning-issue
[41] https://status.openai.com/incidents/01KY7SX5MYJ2BP51X5MXAPYX71/write-up and https://thenextweb.com/news/openai-outage-chatgpt-codex-api-july-2026
[42] https://artificialanalysis.ai/models/gpt-6-luna-non-reasoning
[43] https://cloud.google.com/vertex-ai/generative-ai/pricing
[44] https://arxiv.org/html/2603.02206v2

The Daily post from Feb 2026 (https://www.daily.co/blog/benchmarking-llms-for-voice-agent-use-cases/) is superseded by [2] and [3]; its results table is an image I could not read.

# Research: speech-to-text and text-to-speech for Indian phone audio
Searched 11 December 2026. Nothing was tested hands-on; "vendor" marks a vendor claim with no independent confirmation and UNVERIFIED marks anything without a source.

# Speech models for an India inbound banking phone agent — research as of 11 Dec 2026

Numbers in [n] refer to the source list at the end. "Vendor" means a vendor claim with no independent confirmation. Nothing was tested hands-on; everything here comes from docs, pricing pages and published benchmarks.

## 1. Sarvam claims — verified, with corrections

Both models exist and the draft plan's claims mostly hold.

**Saaras v4 (`saaras:v4`)**
- **Launch:** the launch blog is dated 25 Sep 2026; a changelog entry of 3 Sep 2026 already lists it on the Realtime API [3][4].
- **Languages:** 23 (22 Indian plus English, including global accents) [1].
- **Modes:** `transcribe`, `translate`, `verbatim`, `translit`, `codemix`. Mode applies to final transcripts only; partials are always plain transcription [1][2].
- **Streaming:** WebSocket at `wss://api.sarvam.ai/speech-to-text-realtime/ws` [2].
- **8 kHz:** `sample_rate` accepts 8000 or 16000 and `encoding` accepts `mulaw`, `alaw` or `linear16` [2].
- **Keyterms:** up to 50, v4 only, and they bias finals only; Sarvam's LiveKit guide suggests about 10 [1][13].
- **Language ID:** `language_code=auto` returns `language` and `language_confidence` per utterance [2].
- **End of speech:** server events `vad.speech_start` and `vad.speech_end`. The default `silence_duration_ms` is 1000, which would break the latency target unless lowered [2].
- **Timestamps:** word-level timestamps were added on 26 Nov 2026 on REST/batch. Realtime finals carry only `start_s`/`end_s`, with no word array or confidence [4][2].
- **Latency:** under 150 ms to first token (vendor) [3].
- **Accuracy:** no v4 word-error-rate numbers are published as text (charts only). Published figures are 5.22% language-ID error and 16.03% WER on a keyterm benchmark [3]. Saaras v3 scored about 19% on IndicVoices [16].
- **Price:** ₹0.49/min realtime (about ₹29.4/hour) on pay-as-you-go, falling to ₹0.38 on the Business plan [5].

**Bulbul v4 Flash (`bulbul:v4-flash`)**
- **Launch:** 13 Oct 2026 [8].
- **Latency:** under 250 ms to first audio "in production" (vendor; no p50/p95 published) [8].
- **Price:** ₹2 per 1,000 characters, i.e. ₹20 per 10K [5].
- **Languages:** 11 codes accepted, with dedicated personas for 9. Malayalam and Odia have no dedicated voices, and the docs conflict on whether to use any v4 persona or fall back to `bulbul:v3` [7][13][17].
- **Telephony output:** 8000 Hz with `mulaw` [7][13].
- **Controls:** `pace` 0.5–2.0, `pitch` ±0.5, `loudness`, `temperature` 0.01–1.0 (default 0.6). No SSML [7][10].
- **Pronunciation dictionary:** `dict_id`, 100 entries per language, 10 dictionaries per account; works on WebSocket [12].
- **Voices:** 200+ personas named `name_language_style`. Banking and customer styles include `shubh_enhi_banking`, `simran_enhi_banking_expressive`, `ishita_hi_banking`, `ritu_hi_banking`, `ishita_enhi_customer` and `simran_enhi_customer`. Sarvam's ranked customer-care picks are `aparna_hi_customer` and `shubh_hi_customer`. Genders are not listed in the docs [9][10].
- **Numbers, dates, currency:** a "contextual normalisation layer" handles them (e.g. EMI spelled out, PAN read as a word). Docs say to write numbers as printed (`5,00,000` is fine) and to set `enable_preprocessing=true`; another Sarvam page says normalisation is always on for v4 Flash. No lakh/crore or digit-by-digit rules are documented [8][10][11][13].
- **Script:** each language in its own script; romanised Hindi "noticeably reduces quality" [7][10].

**Account limits and data**
- **Rate limits:** 150 / 200 / 1,000 / 4,000 requests per minute for pay-as-you-go / Pro / Growth / Business. No concurrency numbers are published, and bursts of new sockets can be rejected with close code 1003 [6].
- **Free credits:** ₹100, non-expiring [5].
- **Retention:** indefinite until a workspace owner sets a period; zero retention is selectable for model APIs [14].
- **Residency:** managed service runs on Azure Central India; ISO 27001 certified, SOC 2 Type II report available; VPC and on-prem options exist [15].

## 2. Streaming speech-to-text alternatives

| Model | Hinglish | Latency | Price | 8 kHz | Notes |
|---|---|---|---|---|---|
| Sarvam `saaras:v4` | Yes, `codemix` mode | <150 ms first token (vendor) | ₹0.49/min | Yes, mu-law | 23 languages; India-hosted [1][2][5] |
| Deepgram Nova-3 Multilingual | Yes, 10-language code-switching | ~100 ms first transcript (measured by Smallest) | $0.0058/min, +$0.0013 for keyterms | UNVERIFIED on the pages read | 150 concurrent streams on pay-as-you-go [18][19] |
| Deepgram Flux Multilingual (`flux-general-multi`) | Yes; Hindi is supported (GA 29 Apr 2026) | Model-based end-of-turn | $0.0078/min | UNVERIFIED | Hindi+English hints; no Hindi-English example published [19][20] |
| ElevenLabs Scribe v3 Live / v2 Realtime | Hindi listed; code-switching not documented | ~150 ms | $0.22/hour | PCM 8–48 kHz, mu-law | Weak on real Hinglish calls (see below) [21][22][23] |
| Soniox `stt-rt-v6` | Claims mid-sentence switching | <200 ms (vendor); 249 ms measured | $0.12/hour | UNVERIFIED | Accuracy claims are its own [18][24] |
| AssemblyAI Universal-3.6 Pro Realtime | Claimed | — | ~$0.45/hour (UNVERIFIED) | UNVERIFIED | The cheaper Universal-Streaming Multilingual has no Hindi [25] |
| Google Chirp 3 | Hindi GA, streaming | — | ~$0.016/min | UNVERIFIED | 4.32% on an English-weighted index [26][37] |
| OpenAI `gpt-live-transcribe` / `gpt-realtime-whisper` | Hints for code-switching | — | $0.017/min | UNVERIFIED | [27] |
| Smallest Pulse | In-session code-switching | 64 ms (vendor) | ~$0.004/min (UNVERIFIED) | mu-law accepted | Tops its own benchmark [18][38] |
| Gnani Vachana | Hinglish, 10 languages | p95 <200 ms (vendor) | Not published | Claimed | [31] |
| Reverie | Claimed | ~200 ms (vendor) | ₹19.9/hour promo (UNVERIFIED) | — | [31] |
| Azure, Bhashini, IndicConformer (self-host) | — | — | UNVERIFIED | — | Community IndicConformer ports report 13.5% on Kathbath Hindi; no telephony data found [39] |

**Independent evidence is thin.** I found no neutral benchmark of Hindi/Hinglish streaming accuracy on phone audio.
- The closest is Smallest.ai's own test on 44 real Hindi-English collections calls (July 2026, so it predates Saaras v4): Pulse 29.1%, Nova-3 32.4%, Sarvam Saaras 37.6%, Scribe 46–55% WER [18].
- In that test no provider recalled more than 35% of money amounts correctly [18].
- Artificial Analysis' index is English-weighted and has no Sarvam entry [37].
- A Voice Arena leaderboard reportedly ranks Sarvam first for Hindi, but I could only find a LinkedIn repost (UNVERIFIED).

## 3. Low-latency text-to-speech alternatives

| Model | Hinglish | First audio | Price per 1M chars | 8 kHz | Notes |
|---|---|---|---|---|---|
| Sarvam `bulbul:v4-flash` | Dedicated `enhi` personas | <250 ms (vendor) | ₹2,000 | Yes, mu-law | Banking-style voices [5][7][8] |
| Sarvam `bulbul:v3` | Yes | Slower than Flash | ₹3,000 | Yes | Scored 100% on numbers in an open bench; romanised Hinglish weak [5][30] |
| ElevenLabs `eleven_flash_v2_5` | Hindi (32 languages) | ~100 ms model; 197 ms measured by Vapi | $40 | UNVERIFIED on the pages read | Newer `eleven_v4_turbo` (~100 ms, 90+ languages) costs the same [21][22][40] |
| Cartesia `sonic-3.6` (27 Aug 2026) | Yes; accepts Devanagari, Latin or mixed | <90 ms (vendor); 0.48 s measured from India | ~$37 (third-party) | UNVERIFIED | 10 Indic languages; `language: hi` with `normalization: en-IN` [29][30] |
| Smallest Lightning v3.1 | Hindi "preview" | ~100 ms (vendor) | ~$25 (UNVERIFIED) | Not found | [38] |
| Gemini 3.8 Flash / Flash-Lite TTS | Yes | Not measured | ~$0.015/min; price doubles 1 Jan 2027 | 24 kHz output, resample | Top naturalness in the open bench (judged by a Gemini model) [28][30] |
| Google Chirp 3 HD | Hindi, streaming | — | $30–60 (sources conflict) | — | [41] |
| Murf Falcon 2 | 35+ languages | <100 ms (vendor) | ~$10 | — | [42] |
| Azure Hindi neural, OpenAI TTS, Hume Octave, Rime Arcana v3 | — | — | UNVERIFIED | — | Rime lists Hindi via a gateway doc only; nothing found on Hume Hindi [42] |

The one open benchmark (hindi-voice-bench, Sept 2026) found that no model lost clarity at 8 kHz, but it did not run Bulbul v4 Flash and used an AI listener rather than human raters [30].

## 4. Regional language coverage

| Language | Sarvam STT / TTS | Deepgram STT + Cartesia TTS | ElevenLabs STT / Flash v2.5 TTS |
|---|---|---|---|
| Hindi, Indian English | Yes / Yes | Yes / Yes | Yes / Yes |
| Marathi, Gujarati, Bengali, Telugu | Yes / Yes | Nova-3 monolingual only (no code-switching) / Yes | Scribe claims 90+ languages (per-language UNVERIFIED) / No |
| Tamil | Yes / Yes | Monolingual / Yes | Same / Yes |
| Kannada | Yes / Yes | Batch model only / Yes | Same / No |
| Punjabi | Yes / Yes | Unconfirmed on Nova-3 / Yes | Same / No |
| Malayalam, Odia | Yes / accepted, no dedicated v4 voice | Not found / Yes | Same / No |

Sources: [1][7][21][29][36].

Rajasthani/Marwari is not on any commercial list I found, so it falls back to Hindi. Research reports 53–76% WER on Rajasthani varieties with standard models; the open SraVaani model lists Marwari but with roughly 40% error [35].

## 5. Speech-to-speech models

- **OpenAI:** `gpt-realtime-2.1` costs $32 / $64 per 1M audio tokens in/out, with function calling. `gpt-live-1.1` is full-duplex at $0.05 per active minute. mu-law and SIP support on these versions is UNVERIFIED on the current pages [27].
- **Gemini Live:** `gemini-4-live` and `gemini-3.8-live` cost $0.005/min in and $0.018/min out, with tool use and "70 languages". Audio is 16 kHz PCM in and 24 kHz out, so mu-law needs resampling. Hindi is not named on the page I read [28].
- **Sarvam:** no speech-to-speech model found; only its managed cascaded Voice Agents product, "as low as ₹3 a minute" [3].
- **Drawbacks for a bank:** transcripts come from a separate model and are a "rough guide"; scripts can be paraphrased; OpenAI notes hallucinated function responses; checks happen only after the caller has heard the reply. A March 2026 study found speech-to-speech agents completed 26–38% of tasks under noise and accents versus 85% for a text agent [33].

## 6. Practical voice-quality tips

- **Script:** have the LLM emit Hindi in Devanagari and English words in Latin script, e.g. "आपका order confirm हो गया है". Sarvam's `codemix` transcripts use the same convention, so both sides of the LLM match [1][7][10].
- **Numbers:** generic engines misread Indian grouping (1,50,000 read as "one hundred fifty thousand"). Synthesise 20 real amounts and listen to each. Since Sarvam documents no digit-by-digit rule, expand "ending 1234" to spaced digits or words in your own code [10][34][43].
- **Chunking:** buffer LLM output to full sentences, then send `config`, `text`, `flush` on one persistent socket. Mid-sentence splits are audible [10].
- **Turn-taking on phone lines:** Sarvam suggests silence 500 ms, minimum speech 200 ms, start threshold 0.7, `stream_type=fast`, and disabling interruptions during read-backs [13].
- **Noise filters:** Krisp's own data shows large gains with competing speakers (35.9% to 10.9% WER) but worse results on "challenging single-speaker" audio (8.0% to 11.6%). ai-coustics ships 8 kHz models. Neither publishes narrowband WER, so A/B on your own recordings [32].
- **8 kHz vs upsampling:** Sarvam's docs disagree on whether to send native 8 kHz or upsample to 16 kHz; test both [13].

## Recommendation

**STT primary — Sarvam `saaras:v4` realtime.** Start with:
- `model=saaras:v4` set explicitly (docs disagree on the default)
- `language_code=hi-IN`, with `auto` as an A/B arm for regional callers
- `mode=codemix`, `stream_type=fast`
- `encoding=mulaw`, `sample_rate=8000`
- `endpointing=vad`, `silence_duration_ms=500`, `min_speech_duration_ms=200`, `threshold=0.7`
- 10–50 keyterms in native script

**STT backup — Deepgram `flux-general-multi`** with Hindi and English hints. Nova-3 Multilingual is the cheaper option.

**TTS primary — Sarvam `bulbul:v4-flash` over WebSocket.** Start with:
- speaker `shubh_enhi_banking`, auditioned against `ishita_enhi_customer` and `aparna_hi_customer`
- `language_code=hi-IN`, 8000 Hz `mulaw`
- `pace=0.92`, `temperature=0.6`, `enable_preprocessing=true`
- a `dict_id` for brand and place names

**TTS backup — Cartesia `sonic-3.6`** (`language: hi`, `normalization: en-IN`). It tolerates romanised text and covers all ten regional languages. ElevenLabs Flash v2.5 costs more and covers only Hindi and Tamil among the regional set; if you stay with ElevenLabs, evaluate `eleven_v4_turbo` instead.

**LLM script:** Devanagari for Hindi, Latin for English, digits with Indian grouping for amounts, and app-side expansion for account digits.

**Three biggest risks**
1. **Accuracy on real calls is unproven.** The only cross-vendor test on real Hinglish calls shows 29–38% WER and under 35% amount recall for every provider. Read back every amount and digit string, offer keypad entry, and run your own 30–50 clip test before committing.
2. **Latency and capacity.** The 1000 ms default silence, the unverified 250 ms first-audio claim, unpublished concurrency limits and burst rejections all threaten the 1.2–1.5 s target. Sarvam's own "good" bar is p50 under 900 ms end to end. Sarvam is also a single vendor for both legs.
3. **Compliance.** Sarvam retains data indefinitely until you set a retention period. I found no India-hosting statement for Deepgram or Cartesia, and ElevenLabs offers India residency only as an enterprise claim, so a failover could move call audio offshore.

## Sources
1. https://docs.sarvam.ai/api/getting-started/models/saaras
2. https://docs.sarvam.ai/api-reference/speech-to-text/transcribe/realtime/ws
3. https://www.sarvam.ai/blogs/introducing-saaras-v4
4. https://docs.sarvam.ai/changelog.md and https://docs.sarvam.ai/changelog/2026/9/3.md
5. https://www.sarvam.ai/api-pricing
6. https://docs.sarvam.ai/api/getting-started/ratelimits
7. https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul
8. https://www.sarvam.ai/blogs/bulbul-v4-flash/
9. https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/voices
10. https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/best-practices.md
11. https://docs.sarvam.ai/api-reference/text-to-speech/convert
12. https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/pronunciation-dictionary.md
13. https://docs.sarvam.ai/api/integration/livekit-production-best-practices
14. https://docs.sarvam.ai/api/platform/data-retention.md
15. https://www.sarvam.ai/trust-center
16. https://sarvam.ai/blogs/asr
17. https://docs.sarvam.ai/api/getting-started/models
18. https://smallest.ai/benchmarks/stt
19. https://deepgram.com/pricing.md
20. https://deepgram.com/blog/introducing-flux-multilingual
21. https://elevenlabs.io/docs/models
22. https://elevenlabs.io/pricing/api
23. https://elevenlabs.io/realtime-speech-to-text
24. https://soniox.com/pricing and https://soniox.com/compare-stt/soniox-vs-elevenlabs/hindi
25. https://www.assemblyai.com/languages/hindi and https://www.assemblyai.com/pricing.md
26. https://docs.cloud.google.com/speech-to-text/docs/models/chirp-3 and https://cloud.google.com/speech-to-text/pricing
27. https://developers.openai.com/api/docs/models, https://developers.openai.com/api/docs/models/gpt-realtime-2.1, https://developers.openai.com/api/docs/models/gpt-live-1.1, https://developers.openai.com/api/docs/models/gpt-live-transcribe
28. https://aistudio.google.com/docs/pricing and https://aistudio.google.com/docs/live-api
29. https://docs.cartesia.ai/build-with-cartesia/tts-models/latest.md, https://docs.cartesia.ai/changelog/2026, https://www.layer3labs.io/guides/sonic-3-6-pricing
30. https://github.com/Sanyam35/hindi-voice-bench
31. https://huggingface.co/gnani-ai/vachana and https://reverieinc.com/speech-to-text-api-festive-offer/
32. https://krisp.ai/blog/voice-isolation-2-5/ and https://ai-coustics.com/blog/krisp-vs-ai-coustics
33. https://justcall.io/blog/speech-to-speech-vs-cascaded-voice-agents.html and https://arxiv.org/abs/2603.13686
34. https://www.dograh.com/hub/blogs/hindi-hinglish-voice-agents
35. https://arxiv.org/abs/2601.04373 and https://huggingface.co/ARTPARK-IISc/SraVaani-1.0
36. https://developers.deepgram.com/changelog/2026/7/21, https://developers.deepgram.com/changelog/2026/3/17, https://elevenlabs.io/docs/help-center/other/what-languages-do-you-support
37. https://artificialanalysis.ai/speech-to-text/models/saaras
38. https://docs.smallest.ai/waves/model-cards/speech-to-text/pulse, https://smallest.ai/pricing-2, https://docs.smallest.ai/waves/model-cards/text-to-speech/lightning-v-3-1-pro
39. https://huggingface.co/Singla0009/IndicConformer-GGUF
40. https://humannessindex.vapi.ai/models/elevenlabs-flash-v2-5
41. https://docs.cloud.google.com/text-to-speech/docs/chirp3-hd and https://cloud.google.com/text-to-speech/pricing
42. https://murf.ai/falcon-2 and https://docs.slng.ai/api-reference/tts/rime-arcana-v3/arcana-v3-hindi-http.md
43. https://fonadalabs.ai/blog/handling-numbers-dates-and-special-characters-in-tts/

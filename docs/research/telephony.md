# Research: India telephony, Plivo audio streaming and the demo channel
Searched 11 December 2026. UNVERIFIED marks anything without a source or not re-checked.

All claims are from pages fetched today unless marked UNVERIFIED. Four findings change the plan:
- **Caller number is not in the stream.** Plivo's `start` event has no from/to, and Pipecat's Plivo parser returns only `stream_id` and `call_id`.
- **Transfer conflicts with auto hang-up.** Pipecat's Plivo serializer hangs up the call on `EndFrame` by default, which would kill a transfer.
- **16 kHz is not usable as-is.** Pipecat's Plivo serializer is mu-law only.
- **Recording stops after 60 seconds by default.** The Record API's `time_limit` defaults to 60.

## 1. Plivo audio streaming today

**`<Stream>` attributes** ([Stream XML](https://plivo.com/docs/voice-agents/audio-streaming/xml/stream)):

| Attribute | Values | Default |
|---|---|---|
| `bidirectional` | true / false | false |
| `audioTrack` | inbound / outbound / both (must be inbound when bidirectional) | inbound |
| `streamTimeout` | seconds | 86400 |
| `contentType` | `audio/x-mulaw;rate=8000`, `audio/x-l16;rate=8000`, `audio/x-l16;rate=16000` | see note |
| `keepCallAlive` | true / false | false |
| `extraHeaders` | `k1=v1;k2=v2`, max 512 bytes, characters A–Z a–z 0–9 only | none |
| `statusCallbackUrl` / `statusCallbackMethod` | URL / GET, POST | none / POST |
| `noiseCancellation` / `noiseCancellationLevel` | "true","false" / 60–100 | "false" / 85 |

- **Set `contentType` explicitly.** The XML page gives the default as L16 8 kHz; the [streaming guide](https://www.plivo.com/docs/voice-agents/audio-streaming/concepts/audio-streaming-guide) says mu-law 8 kHz.
- **Status callbacks** (started / stopped / failed) carry CallUUID, StreamID, From, To, Direction, StatusReason and Duration.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Stream bidirectional="true" keepCallAlive="true" audioTrack="inbound"
          contentType="audio/x-mulaw;rate=8000" streamTimeout="900"
          statusCallbackUrl="https://bot.example.com/plivo/stream-status"
          extraHeaders="from=9198XXXXXXXX;lang=hi">
    wss://bot.example.com/ws
  </Stream>
  <Wait length="30"/>
</Response>
```

**WebSocket protocol** ([protocol reference](https://plivo.com/docs/voice-agents/audio-streaming/concepts/audio-streaming-reference)):

```json
{"event":"start","sequenceNumber":0,"start":{"callId":"..","streamId":"..","accountId":"..","tracks":["inbound"],"mediaFormat":{"encoding":"..","sampleRate":8000}},"extra_headers":".."}
{"event":"media","streamId":"..","media":{"track":"inbound","timestamp":"..","chunk":1,"payload":"<b64, ~20 ms>"}}
{"event":"dtmf","streamId":"..","dtmf":{"track":"inbound","digit":"5","timestamp":".."}}
// server -> Plivo
{"event":"playAudio","media":{"contentType":"audio/x-mulaw","sampleRate":8000,"payload":"<b64>"}}
{"event":"clearAudio","streamId":".."}      // reply: {"event":"clearedAudio",...}
{"event":"checkpoint","streamId":"..","name":"greeting"}  // reply: {"event":"playedStream","name":"greeting"}
{"event":"sendDTMF","dtmf":"1234"}
```

- **Caller number:** not in `start`. From/To arrive at the Answer URL and in the status callbacks. [Pipecat's parser](https://reference-server.pipecat.ai/en/latest/_modules/pipecat/runner/utils.html) drops `extra_headers`.
  - Recommended: store `CallUUID -> From` in the Answer handler and look it up by `call_id`.
  - Alternatives: a query parameter on the wss URL (the pattern in the [Pipecat guide](https://docs.pipecat.ai/pipecat/telephony/plivo-websockets)), or `GET /Call/{uuid}/?status=live`, which returns `from` ([Calls API](https://plivo.com/docs/voice/api/calls)).
  - If using `extraHeaders`, drop the `+` because only alphanumerics are allowed.
- **`stop` event:** the XML page says the server receives a Stop event; the protocol reference does not document one. Schema UNVERIFIED, so treat WebSocket close as the end.
- **Limits:**
  - One stream per call; duration equals the call's.
  - About 60 s playback queue, 64 KB per message, wss URL up to 2048 characters ([guide](https://www.plivo.com/docs/voice-agents/audio-streaming/concepts/audio-streaming-guide)).
  - India region default: 50 concurrent calls, inbound 10 calls per second, 30-second billing pulse ([account limits](https://plivo.com/docs/voice/concepts/account-limits)).
- **India pricing** ([pricing page](https://www.plivo.com/voice/pricing/in/)):

| Item | Price |
|---|---|
| Inbound and outbound domestic | ₹0.38/min each |
| Audio streaming | included |
| Number rental | ₹200/month |
| Browser SDK / WebRTC | ₹0.25/min |
| Recording | ₹0 (storage free for 90 days) |
| Toll-free | not listed — UNVERIFIED |

- **16 kHz:** Plivo offers `audio/x-l16;rate=16000` and recommends mu-law 8 kHz as the native, lowest-latency format.
  - Whether Indian carrier legs are ever wideband is not documented. Assume G.711 narrowband that is simply upsampled — UNVERIFIED.
  - Upsampling adds no information ([Soniox](https://soniox.com/wiki/audio-formats-speech-recognition), a vendor wiki).
  - [Pipecat's serializer source](https://reference-server.pipecat.ai/en/latest/_modules/pipecat/serializers/plivo.html) hard-codes mu-law both ways, so L16 would need a custom serializer.
  - Recommendation: stay on mu-law 8 kHz and use a speech-to-text model tuned for telephony.

## 2. DTMF

- **Delivery:** digits arrive in-band on the same WebSocket as `dtmf` events. No `<GetDigits>`/`<GetInput>` is needed.
- **Why not GetInput:** with `keepCallAlive="true"` the Stream runs exclusively, so using GetInput would mean transferring the call to new XML and reopening a stream (inference from the [DID forward page](https://plivo.com/docs/voice/use-cases/transfer-to-human-agent/did-forward)).
- **Pipecat:** the serializer maps `dtmf.digit` to `InputDTMFFrame(KeypadEntry(digit))`. Invalid digits are dropped with a warning. It has no `sendDTMF` or checkpoint handling ([source](https://reference-server.pipecat.ai/en/latest/_modules/pipecat/serializers/plivo.html)). Pipecat also has a [DTMF aggregator](https://docs.pipecat.ai/api-reference/server/utilities/dtmf-aggregator).
- **Reliability in India:** no carrier-specific data for Jio, Airtel or Vi — UNVERIFIED.
  - [Exotel's support note](https://support.exotel.com/support/solutions/articles/3000091334-troubleshooting-with-dtmf-gather-ivr-) says DTMF loss is more common in India because calls mix IP and PSTN legs.
  - Causes it lists: fast key presses, speaker mode, background noise.
  - Mitigation: prompt for slow presses ending with `#`, do not read digits back, and offer a spoken fallback.
- **Privacy:** keep keyed digits out of LLM context and logs.

## 3. Transfer to a human

Plivo documents three options ([overview](https://www.plivo.com/docs/voice/use-cases/transfer-to-human-agent)).

**Cold transfer to a phone number** ([DID forward](https://plivo.com/docs/voice/use-cases/transfer-to-human-agent/did-forward), [Calls API](https://plivo.com/docs/voice/api/calls)):

```bash
curl -u AUTH_ID:AUTH_TOKEN -H "Content-Type: application/json" \
  -d '{"legs":"aleg","aleg_url":"https://bot.example.com/plivo/transfer","aleg_method":"POST"}' \
  https://api.plivo.com/v1/Account/{auth_id}/Call/{call_uuid}/
```
```xml
<Response>
  <Speak>Connecting you to a colleague now.</Speak>
  <Dial callerId="+9180XXXXXXXX" dialMusic="https://bot.example.com/hold.xml"
        action="https://bot.example.com/plivo/dial-status">
    <Number>+9198XXXXXXXX</Number>
  </Dial>
</Response>
```

- **Order matters:** call the Transfer API first, then close the WebSocket (or `DELETE /Call/{uuid}/Stream/`). Stopping the stream first lets the leg run off the end of its XML; the trailing `<Wait>` is the safety net.
- **Pipecat gotcha:** `auto_hang_up=True` (the default) sends `DELETE /Call/{uuid}/` on `EndFrame`/`CancelFrame`. For transfers, build the serializer with `PlivoFrameSerializer.InputParams(auto_hang_up=False)` and hang up explicitly on normal endings.
- **India rules:** the caller ID must be a Plivo-rented Indian number and both legs must be in India, or the call fails with `violates_media_anchoring` ([India calling](https://www.plivo.com/docs/voice/concepts/india-calling)).
- **Cost and status:** the transfer leg is billed as outbound. The `action` URL receives `DialStatus` and `DialHangupCause` ([troubleshooting](https://plivo.com/docs/voice/use-cases/transfer-to-human-agent/troubleshooting)).
- **Context for the human:** DID forward carries no headers. Push a summary to a dashboard webhook keyed by CallUUID just before the transfer (design recommendation). SIP Auth Forward can carry context in SIP headers. A spoken whisper via `<Dial confirmSound/confirmKey>` was not re-checked today — UNVERIFIED.
- **Warm transfer** ([Multiparty Call](https://plivo.com/docs/voice/use-cases/transfer-to-human-agent/multiparty-call)) — the only documented route:
  1. The caller joins `<MultiPartyCall role="customer" stayAlone="true" endMpcOnExit="true">`.
  2. The bot is added via API with `role:"ai-agent"`, `ai_agent_stream_service_url` and `ai_agent_stream_content_type`.
  3. To transfer: `{"hold":true}` on the caller, add `role:"agent"`, the bot briefs the human, unhold, then DELETE the AI participant.
  - Use hold, not mute; a muted caller still hears the briefing.
  - Whether the Pipecat serializer works unchanged in this mode is UNVERIFIED. It is too risky for a hackathon; use cold transfer plus a screen-pop.

## 4. Recording and India compliance

- **Record API:** `POST /v1/Account/{auth_id}/Call/{call_uuid}/Record/` ([Calls API](https://plivo.com/docs/voice/api/calls)).
  - `time_limit` defaults to 60 s — set it to about 3600.
  - Other parameters: `file_format` mp3/wav, `record_channel_type` mono/stereo, `callback_url`.
  - Use during a `<Stream>` is not explicitly documented — UNVERIFIED, test on day 1. Pipecat-side audio capture is the fallback.
- **Recording access:** URLs are public by default; enable Basic Auth in Voice Settings ([Recordings](https://plivo.com/docs/voice/api/recordings)).
- **Numbers and KYC** ([rent India numbers](https://www.plivo.com/docs/numbers/rent-india-numbers)):
  - Indian numbers need an India-data-region organisation, which cannot be changed later, and an India-registered business.
  - KYC takes one of: GST certificate, Certificate of Incorporation, or Udyam certificate. The first application must be signed and sealed.
  - 080/022 landline-series review is automated, typically within 5 minutes, so a new inbound number can be same-day.
  - Callers must dial with a leading 0 or +91.
- **160 series:** for BFSI service and transactional calls, via Tata DLT, about 7–14 business days ([160 series](https://plivo.com/docs/voice/concepts/160-series-provisioning)). Not feasible for the hackathon, and inbound support is not stated. The landline series is described as for non-BFSI use; fine for a demo, but flag it for production.
- **Carrier reachability (Jio, Airtel, Vi):** not documented — UNVERIFIED. Test from all three SIMs.
- **Bot location:** Plivo requires both call legs in India. For SIP it says the platform must terminate media in India (hangup code 4590) ([calling in India](https://plivo.com/docs/voice-agents/sip-trunking/deploy/calling-in-india)). Whether a `<Stream>` WebSocket server must be in India is not stated — UNVERIFIED. Host in Mumbai regardless.
- **Disclosure:** vendor blogs recommend an opening line stating that the caller is speaking with an AI and the call may be recorded ([Exotel glossary](https://exotel.com/glossary/call-recording-compliance-in-india/), [caller.digital](https://caller.digital/blog/dpdp-vs-trai-consent-voice-recordings-audit-trail-india-2026)). Not primary law — UNVERIFIED.

## 5. Latency

- **Media anchor:** India-region accounts anchor in Plivo's Mumbai region ([calling in India](https://plivo.com/docs/voice-agents/sip-trunking/deploy/calling-in-india)).
- **Webhooks:** the origin region is selectable with a URL fragment, e.g. `https://bot.example.com/answer#er=mumbai` ([callback configurations](https://plivo.com/docs/voice/concepts/callback-configurations)).
- **Targets:** Plivo's [guide](https://www.plivo.com/docs/voice-agents/audio-streaming/concepts/audio-streaming-guide) suggests network round trip under 100 ms, speech-to-text under 200 ms, LLM under 500 ms and text-to-speech under 200 ms. It recommends Mumbai for the server.
- **Measured added latency for the WebSocket hop:** none published — UNVERIFIED. Measure it with `checkpoint`/`playedStream` and media timestamps.
- **Tips:**
  - Run the bot in AWS ap-south-1 with STT, LLM and TTS endpoints in or near India.
  - Keep the pipeline at 8 kHz in and out to avoid resampling.
  - Send small frames; Plivo sends about 20 ms chunks.
  - Keep a warm process, since callers expect audio within a second or two ([Pipecat production notes](https://docs.pipecat.ai/pipecat/deployment/telephony-in-production)).
  - Barge-in is already wired: the serializer sends `clearAudio` on `InterruptionFrame`.
  - TCP_NODELAY and avoiding proxy buffering are general engineering advice, not from a vendor source.

## 6. Alternatives

| Provider | India inbound | Pipecat support | Notes |
|---|---|---|---|
| [Exotel Voicebot applet](https://developer.exotel.com/docs/agentstream/stream-voicebot-applet) | Yes | [Core serializer](https://docs.pipecat.ai/api-reference/server/services/serializers/exotel), DTMF, no auto hang-up | `start` includes `from`/`to`; PCM16 at 8/16/24 kHz; chunks in multiples of 320 bytes, minimum 3.2 KB. Number ₹500–1,000/month indicative ([pricing model](https://developer.exotel.com/docs/billing/pricing-model)); per-minute rate is plan-based — UNVERIFIED |
| [Vobiz](https://vobiz.ai/pricing) | Yes | [Community `pipecat-vobiz`](https://docs.pipecat.ai/api-reference/server/services/serializers/vobiz), **no DTMF** | Plivo-like protocol; number from $5/month, voice "from ₹0.42/min" |
| [Telnyx](https://telnyx.com/release-notes/india-local-voice-numbers) | Mobile numbers in 4 districts since 17 Sep 2026, KYC required | Core serializer | India pricing UNVERIFIED |
| [Twilio](https://www.twilio.com/en-us/guidelines/in/regulatory) | Only +91 800 toll-free, address must be outside India | Core serializer | Not viable for local inbound |
| [Vonage](https://api.support.vonage.com/hc/en-us/articles/20053288510620-India-Voice-Features-and-Restrictions) | No self-serve India numbers (article undated) | Core serializer | — |
| [Daily PSTN](https://docs.daily.co/docs/guides/features/dial-in-dial-out/pstn-international-dialin) | India "Ask Sales"; self-serve numbers are US/Canada only | DailyTransport | — |
| [LiveKit SIP](https://docs.livekit.io/telephony/features/region-pinning/) | Works with a Plivo/Vobiz trunk and India region pinning | LiveKit transport | Different architecture |
| Ozonetel, Knowlarity | No public bidirectional stream docs found | None | Knowlarity appears webhook-driven ([third-party guide](https://smallest.ai/blog/voice-ai-exotel-knowlarity-integration-guide)) — UNVERIFIED |
| Tata Tele, Airtel IQ | Nothing found | None | UNVERIFIED |

**Most dependable second option: Exotel.** It has a first-party Pipecat serializer, DTMF, and the caller number in `start`. Its account and KYC lead time is UNVERIFIED, so start it on day 1.

## 7. Browser backup

- **Fastest: SmallWebRTCTransport.** Pipecat's dev runner serves all transports from one bot file; `create_transport` accepts keys `"webrtc"` and `"plivo"`, and a prebuilt UI is served at `/client` ([runner guide](https://docs.pipecat.ai/api-reference/server/utilities/runner/guide), [prebuilt UI](https://pypi.org/project/pipecat-ai-small-webrtc-prebuilt/)). It is wideband, has browser echo cancellation, and no telephony dependency. It is not a faithful copy of the phone path: no 8 kHz, no CallUUID, no Plivo transfer.
- **Most faithful: Plivo Browser SDK.** The endpoint is attached to the same Plivo application, so the call runs through the same Answer URL, `<Stream>`, mu-law pipeline and transfer logic at ₹0.25/min. `client.sendDtmf()` exists ([SDK FAQ](https://docs.plivo.com/docs/faq/voice-api-and-SIP-trunking/sdk-and-endpoints)).
  - Docs only show `<Dial>` in the answer XML; returning `<Stream>` to an endpoint call is UNVERIFIED.
  - Needs UDP, at least 50 kbps, jitter under 30 ms.
  - The `From` value will be a SIP URI, so customer lookup needs a demo mapping.
- **Verdict:** a real phone on the mobile network is the most venue-proof channel because it avoids hall Wi-Fi. Use the Plivo Browser SDK as the faithful backup, tethered to a phone hotspot or wired, and SmallWebRTC as the last resort that works even if Plivo is down.

## 8. Stage-demo practicalities

No first-hand 2025–26 stage post-mortem was found. The evidence below is developer posts and guides.

- **Echo causes self-interruption.** When agent audio plays through a path the echo canceller has no reference for, nothing is cancelled and the bot barges in on itself ([dev.to, Sep 2026](https://dev.to/tashthemaker/barge-in-for-eight-ai-voices-what-it-took-to-let-people-interrupt-a-live-ai-group-call-4ll)). The PSTN leg gives no echo cancellation for a speakerphone next to a PA system. Do not hold a speakerphone to a microphone.
- **Fixes from that post:**
  - Require about 300 ms of sustained, clearly louder speech before yielding.
  - Treat "yeah"/"mm-hmm" as backchannel.
  - Drop transcripts that are 70% or more the agent's own recent words.
  - Log every barge-in decision.
- **Hall noise:** raise the VAD and minimum-words thresholds for the demo profile. Consider Plivo `noiseCancellation="true"` or Pipecat's [Krisp or RNNoise filters](https://docs.pipecat.ai/pipecat/features/krisp-viva).
- **Audio routing (recommendation):** use a wired headset or a wired phone-to-mixer feed so the hall hears both sides without an acoustic loop. A second phone or SIM on a different carrier is the fallback. Test on a real phone line, not a laptop ([AEC guide](https://www.autointerviewai.com/blog/acoustic-echo-cancellation-barge-in-voice-ai-explained-2026)), and carry a recorded backup video.

## Recommended design

- **Primary:** existing Plivo India number → Answer URL (`#er=mumbai`) returning the bidirectional mu-law 8 kHz `<Stream>` plus `<Wait>` → Pipecat `FastAPIWebsocketTransport` with `PlivoFrameSerializer` in ap-south-1.
  - Caller number from a CallUUID map.
  - In-band DTMF.
  - Cold transfer via the Transfer API with a dashboard screen-pop.
  - Record API with `time_limit=3600`.
- **Fallback:** an Exotel number with the same bot via `ExotelFrameSerializer`. A second Plivo number is cheap insurance.
- **Demo day:** real phone on a wired audio feed; Plivo Browser SDK on a hotspot as backup; SmallWebRTC `/client` as last resort; pre-recorded video.

## Day-1 checklist

1. Confirm the Plivo organisation is in the India data region with KYC approved; note the caller ID to use for transfers.
2. Deploy the Answer URL and WebSocket in ap-south-1 over TLS; set `contentType` explicitly.
3. Build the CallUUID→From store and stream status callback; verify the caller lookup.
4. Set `auto_hang_up=False` and write explicit hang-up and transfer functions (Transfer API first, then close the socket).
5. Test the Record API during a stream with `time_limit` set; enable recording Basic Auth.
6. Test inbound calls and DTMF from Jio, Airtel and Vi SIMs.
7. Measure round-trip latency with checkpoints; test barge-in on a real phone and on speakerphone.
8. Start the Exotel signup and KYC.
9. Prototype the Browser SDK call into the same application and confirm `<Stream>` works for endpoint calls.
10. Rehearse with the venue-style audio chain and record a backup.

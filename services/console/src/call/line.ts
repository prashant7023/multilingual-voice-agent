// A phone line in the browser. It speaks the same streaming protocol as Plivo to the agent's
// /web/ws socket: 8 kHz mu-law in 20 ms `media` frames, keypad presses as `dtmf`, and the agent
// answers with `playAudio` (its voice) and `clearAudio` (the caller talked over it). So a call
// from this page runs through exactly the phone pipeline. Keypad digits go straight to the
// socket and are never shown, stored or logged here.

// Served as a plain file (public/mic-worklet.js): some browsers refuse a data: URL worklet.
const workletUrl = `${import.meta.env.BASE_URL}mic-worklet.js`;

export type LineState = "connecting" | "open" | "ended";

export interface LineEvents {
  onState: (state: LineState, reason?: string) => void;
  onLevel?: (mic: number, agentTalking: boolean) => void;
}

const RATE = 8000;

function ulawToFloat(u: number): number {
  u = ~u & 0xff;
  const sign = u & 0x80;
  const exponent = (u >> 4) & 0x07;
  const mantissa = u & 0x0f;
  const t = ((mantissa << 3) + 0x84) << exponent;
  return (sign ? 0x84 - t : t - 0x84) / 32768;
}

function toBase64(bytes: Uint8Array): string {
  let s = "";
  for (let i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
  return btoa(s);
}

function fromBase64(b64: string): Uint8Array {
  const s = atob(b64);
  const out = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
  return out;
}

export class BrowserLine {
  private ws: WebSocket | null = null;
  private ctx: AudioContext | null = null;
  private mic: MediaStream | null = null;
  private node: AudioWorkletNode | null = null;
  private playing = new Set<AudioBufferSourceNode>();
  private playHead = 0;
  private streamId = crypto.randomUUID();
  private state: LineState = "connecting";
  private ended = false;

  constructor(
    private callId: string,
    private token: string,
    private events: LineEvents,
  ) {}

  /** Asks for the microphone, then opens the line. Call from a click: browsers only start
   * audio after a user gesture. */
  async start(): Promise<void> {
    this.mic = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    this.ctx = new AudioContext({ latencyHint: "interactive" });
    await this.ctx.audioWorklet.addModule(workletUrl);
    const source = this.ctx.createMediaStreamSource(this.mic);
    this.node = new AudioWorkletNode(this.ctx, "phone-line-mic");
    source.connect(this.node);
    this.node.port.onmessage = (e) => this.sendFrame(new Uint8Array(e.data.frame), e.data.level);

    const q = new URLSearchParams({ call: this.callId, t: this.token });
    this.ws = new WebSocket(`${agentOrigin()}/web/ws?${q}`);
    this.ws.onopen = () => {
      this.ws!.send(
        JSON.stringify({
          event: "start",
          sequenceNumber: 0,
          start: {
            callId: this.callId,
            streamId: this.streamId,
            accountId: "WEB",
            tracks: ["inbound"],
            mediaFormat: { encoding: "audio/x-mulaw", sampleRate: RATE },
          },
          extra_headers: "",
        }),
      );
      this.setState("open");
    };
    this.ws.onmessage = (e) => this.receive(e.data);
    this.ws.onclose = (e) =>
      this.finish(
        e.code === 1008
          ? "This call link has expired. Start a new call."
          : this.state !== "open"
            ? "Could not reach the agent. Try again in a minute."
            : undefined,
      );
    this.ws.onerror = () => undefined; // onclose follows with the reason
  }

  setMuted(muted: boolean) {
    this.node?.port.postMessage({ muted });
  }

  /** One keypad press, sent as a phone sends it. A short local tone confirms the press. */
  press(digit: string) {
    if (this.ws?.readyState !== WebSocket.OPEN) return;
    this.ws.send(JSON.stringify({ event: "dtmf", streamId: this.streamId, dtmf: { track: "inbound", digit } }));
    this.beep();
  }

  hangUp() {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ event: "stop", streamId: this.streamId }));
      this.ws.close(1000);
    }
    this.finish();
  }

  // --- internals ---------------------------------------------------------------------

  private setState(state: LineState, reason?: string) {
    this.state = state;
    this.events.onState(state, reason);
  }

  private sendFrame(frame: Uint8Array, level: number) {
    if (this.ws?.readyState === WebSocket.OPEN && this.state === "open") {
      this.ws.send(JSON.stringify({ event: "media", streamId: this.streamId, media: { track: "inbound", payload: toBase64(frame) } }));
    }
    const talking = !!this.ctx && this.ctx.currentTime < this.playHead;
    this.events.onLevel?.(level, talking);
  }

  private receive(data: unknown) {
    if (typeof data !== "string") return;
    let msg: { event?: string; media?: { payload?: string } };
    try {
      msg = JSON.parse(data);
    } catch {
      return;
    }
    if (msg.event === "playAudio" && msg.media?.payload) this.play(fromBase64(msg.media.payload));
    else if (msg.event === "clearAudio") this.clear();
  }

  private play(bytes: Uint8Array) {
    const ctx = this.ctx;
    if (!ctx || bytes.length === 0) return;
    const buffer = ctx.createBuffer(1, bytes.length, RATE);
    const ch = buffer.getChannelData(0);
    for (let i = 0; i < bytes.length; i++) ch[i] = ulawToFloat(bytes[i]);
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(ctx.destination);
    // A little slack after a gap, so the first chunk of a reply does not start cut off.
    this.playHead = Math.max(this.playHead, ctx.currentTime + 0.06);
    src.start(this.playHead);
    this.playHead += buffer.duration;
    this.playing.add(src);
    src.onended = () => this.playing.delete(src);
  }

  /** The caller spoke over the agent: drop what is still queued to play. */
  private clear() {
    for (const src of this.playing) {
      try {
        src.stop();
      } catch {
        /* already stopped */
      }
    }
    this.playing.clear();
    this.playHead = 0;
  }

  private beep() {
    const ctx = this.ctx;
    if (!ctx) return;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.frequency.value = 1209;
    gain.gain.value = 0.06;
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.09);
  }

  private finish(reason?: string) {
    if (this.ended) return;
    this.ended = true;
    // Let the goodbye finish playing before the audio is torn down.
    const wait = this.ctx ? Math.max(0, this.playHead - this.ctx.currentTime) : 0;
    window.setTimeout(() => {
      this.clear();
      this.node?.disconnect();
      this.mic?.getTracks().forEach((t) => t.stop());
      this.ctx?.close().catch(() => undefined);
    }, wait * 1000 + 200);
    this.setState("ended", reason);
  }
}

/** Where the agent's socket is. Behind Nginx (and the Vite dev proxy) it shares the page's
 * origin. Locally the bank serves this page on :8001 while `poe phone` runs the agent on :8000,
 * so a page opened at localhost:8001 calls the agent on :8000. */
function agentOrigin(): string {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const local = location.hostname === "localhost" || location.hostname === "127.0.0.1";
  const host = local && location.port === "8001" ? `${location.hostname}:8000` : location.host;
  return `${scheme}://${host}`;
}

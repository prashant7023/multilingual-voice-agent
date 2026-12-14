// Microphone -> phone-line audio, on the audio thread.
// Takes the browser's float samples at the context rate, averages them down to 8 kHz, encodes
// G.711 mu-law and posts one 20 ms frame (160 bytes) at a time, with the frame's level (0-1)
// for the on-screen meter. While muted it sends line silence, as a phone on mute does.

const OUT_RATE = 8000;
const FRAME = 160;
const BIAS = 0x84;
const CLIP = 32635;

function ulaw(sample) {
  let s = Math.max(-32768, Math.min(32767, Math.round(sample * 32767)));
  const sign = s < 0 ? 0x80 : 0;
  if (sign) s = -s;
  if (s > CLIP) s = CLIP;
  s += BIAS;
  let exponent = 7;
  for (let mask = 0x4000; (s & mask) === 0 && exponent > 0; exponent--, mask >>= 1);
  const mantissa = (s >> (exponent + 3)) & 0x0f;
  return ~(sign | (exponent << 4) | mantissa) & 0xff;
}

class PhoneLineMic extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / OUT_RATE; // input samples per output sample
    this.t = 0;
    this.acc = 0;
    this.count = 0;
    this.frame = new Uint8Array(FRAME);
    this.n = 0;
    this.energy = 0;
    this.muted = false;
    this.port.onmessage = (e) => {
      if (e.data && typeof e.data.muted === "boolean") this.muted = e.data.muted;
    };
  }

  process(inputs) {
    const input = inputs[0] && inputs[0][0];
    if (!input) return true;
    for (let i = 0; i < input.length; i++) {
      this.acc += input[i];
      this.count++;
      this.t += 1;
      if (this.t < this.step) continue;
      this.t -= this.step;
      const v = this.muted ? 0 : this.acc / this.count;
      this.acc = 0;
      this.count = 0;
      this.energy += v * v;
      this.frame[this.n++] = this.muted ? 0xff : ulaw(v);
      if (this.n === FRAME) {
        const level = Math.min(1, Math.sqrt(this.energy / FRAME) * 4);
        this.port.postMessage({ frame: this.frame.buffer, level }, [this.frame.buffer]);
        this.frame = new Uint8Array(FRAME);
        this.n = 0;
        this.energy = 0;
      }
    }
    return true;
  }
}

registerProcessor("phone-line-mic", PhoneLineMic);

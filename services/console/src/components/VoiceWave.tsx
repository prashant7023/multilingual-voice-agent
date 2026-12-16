import { Fragment, useEffect, useMemo, useRef, type CSSProperties } from "react";

export type VoiceState = "idle" | "connecting" | "listening" | "talking" | "muted";

type Props = {
  /** Width in CSS px; the bar count follows it. */
  width: number;
  /** Height in CSS px (the tallest bar). Defaults to about half the width. */
  height?: number;
  state?: VoiceState;
  /** 0..1, the caller's microphone level: bars rise with it while listening. */
  level?: number;
  /** Space left empty in the middle, for a button (px). */
  gap?: number;
  className?: string;
};

type Bar = { base: number; tone: "deep" | "soft" | "hot"; phase: number; speed: number };

// One fixed shape, the same on every page: small deterministic random numbers.
function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Bars for one side, from the centre outwards: tall orange bars at the centre (like the
 *  logo's wave), then purple and lavender bars that fall away to the edges. */
function side(count: number, seed: number): Bar[] {
  const r = rng(seed);
  const hot = Math.max(1, Math.round(count * 0.1));
  return Array.from({ length: count }, (_, i) => {
    const x = count === 1 ? 0 : i / (count - 1); // 0 at the centre, 1 at the edge
    const envelope = 1 - 0.78 * Math.pow(x, 0.9);
    const base = i < hot ? 0.86 + 0.14 * r() : Math.max(0.16, envelope * (0.62 + 0.38 * r()));
    const tone: Bar["tone"] = i < hot ? "hot" : r() < 0.32 ? "soft" : "deep";
    return { base, tone, phase: r() * Math.PI * 2, speed: 0.7 + r() * 0.9 };
  });
}

const BAR_W = 4;
const BAR_GAP = 4;

/**
 * A voice waveform in AU colours (the home page hero). Still when idle; a travelling pulse while a
 * call connects; rises with the caller's voice while listening; moves on its own while the
 * agent talks; flat and grey when muted. Honours reduced motion (stays still).
 */
export function VoiceWave({ width, height, state = "idle", level = 0, gap = 0, className = "" }: Props) {
  const h = height ?? Math.round(width * 0.46);
  const barW = width < 64 ? 3 : BAR_W;
  const barGap = width < 64 ? 2 : BAR_GAP;
  const perSide = Math.max(2, Math.floor((width - gap) / 2 / (barW + barGap)));
  const bars = useMemo(() => {
    const right = side(perSide, 0x5a7417);
    const left = side(perSide, 0x1e2a3b);
    return [...left.reverse(), ...right];
  }, [perSide]);

  const refs = useRef<(HTMLElement | null)[]>([]);
  const live = useRef({ state, level });
  live.current = { state, level };
  const reduceMotion = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const moving = !reduceMotion && state !== "idle";

  useEffect(() => {
    const set = (scale: (b: Bar, i: number) => number) =>
      bars.forEach((b, i) => {
        const el = refs.current[i];
        if (el) el.style.height = `${Math.max(barW, Math.round(h * Math.min(1, scale(b, i))))}px`;
      });
    if (!moving) {
      set((b) => (state === "muted" ? 0.14 : b.base));
      return;
    }
    let raf = 0;
    let smooth = 0;
    const started = performance.now();
    const n = bars.length;
    const tick = (now: number) => {
      const t = (now - started) / 1000;
      const { state: s, level: lv } = live.current;
      smooth += (Math.min(1, lv * 2.2) - smooth) * 0.25;
      set((b, i) => {
        const x = Math.abs(i - (n - 1) / 2) / ((n - 1) / 2); // 0 centre .. 1 edge
        const wobble = 0.5 + 0.5 * Math.sin(t * 5 * b.speed + b.phase);
        switch (s) {
          case "connecting":
            return b.base * (0.3 + 0.7 * (0.5 + 0.5 * Math.sin(t * 5 - x * 7)));
          case "listening":
            return b.base * (0.22 + 0.12 * wobble + 0.66 * smooth * (0.55 + 0.45 * wobble));
          case "talking":
            return b.base * (0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 7 * b.speed + b.phase) * Math.cos(t * 2.3 + x * 3)));
          case "muted":
            return 0.14;
          default:
            return b.base;
        }
      });
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [bars, h, barW, moving, state]);

  const style = { width, height: h, "--bar-w": `${barW}px`, "--bar-gap": `${barGap}px` } as CSSProperties;
  return (
    <span className={`voice-wave ${state} ${className}`} style={style} aria-hidden>
      {bars.map((b, i) => (
        <Fragment key={i}>
          {gap > 0 && i === perSide && <span className="voice-wave-gap" style={{ width: gap }} />}
          <i
            ref={(el) => {
              refs.current[i] = el;
            }}
            className={b.tone}
            style={{ height: Math.max(barW, Math.round(h * (state === "muted" ? 0.14 : b.base))) }}
          />
        </Fragment>
      ))}
    </span>
  );
}

import { useEffect, useRef, useState, type CSSProperties } from "react";
import { getOrbRenderer, splitmix32, type OrbRenderer } from "../call/orbRenderer";

export type OrbState = "idle" | "connecting" | "listening" | "talking" | "muted";

/** Teal, the site's one accent: [darker, lighter]. */
const COLORS: [string, string] = ["#0E8C9C", "#9BE7EE"];
const SEED = 0x5a7417; // one fixed resting shape, the same on every page

// How fast the orb's time runs in each state (0 = still). Listening speeds up with the
// caller's voice level.
const SPEED: Record<OrbState, number> = { idle: 0, connecting: 0.6, listening: 1, talking: 2.4, muted: 0.25 };

const RIM_MIN_PX = 64; // orbs this wide or wider sit in a rim
const RIM_PAD_PX = 4;

type Props = {
  /** Size in CSS px. */
  size: number;
  state?: OrbState;
  /** 0..1, the caller's microphone level: the orb swells and quickens with it. */
  level?: number;
  className?: string;
};

/**
 * The agent's voice orb, the same one our CRM uses (the ElevenLabs widget orb, drawn by a
 * shared WebGL2 renderer). Still when idle; moves while a call is connecting or live.
 * Falls back to a CSS gradient where WebGL2 is unavailable.
 */
export function VoiceOrb({ size, state = "idle", level = 0, className = "" }: Props) {
  const renderer = getOrbRenderer();
  const rim = size >= RIM_MIN_PX;
  const style = { width: size, height: size, "--level": state === "muted" ? 0 : level } as CSSProperties;
  return (
    <span className={`voice-orb ${rim ? "rim" : ""} ${state} ${className}`} style={style} aria-hidden>
      {renderer ? (
        <GlOrb renderer={renderer} inner={rim ? size - RIM_PAD_PX * 2 : size} state={state} level={level} />
      ) : (
        <span className="voice-orb-well fallback" />
      )}
    </span>
  );
}

function GlOrb(props: { renderer: OrbRenderer; inner: number; state: OrbState; level: number }) {
  const { renderer, inner, state } = props;
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawRef = useRef<(() => void) | null>(null);
  const [drawn, setDrawn] = useState(false);
  const sim = useRef<{ time: number; offsets: Float32Array } | null>(null);
  if (!sim.current) {
    const rnd = splitmix32(SEED);
    sim.current = { offsets: Float32Array.from({ length: 7 }, () => rnd() * Math.PI * 2), time: rnd() * 1000 };
  }
  const live = useRef({ state, level: props.level });
  live.current = { state, level: props.level };

  const reduceMotion = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const active = SPEED[state] > 0 && !reduceMotion;

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const px = Math.max(1, Math.min(512, Math.round(inner * dpr)));
    canvas.width = px;
    canvas.height = px;
    const draw = () => {
      const ok = renderer.draw(ctx, px, px, { ...sim.current!, color1: COLORS[0], color2: COLORS[1] });
      if (ok) setDrawn(true);
    };
    drawRef.current = draw;
    draw();
    const unsubscribe = renderer.subscribe(draw);
    return () => {
      unsubscribe();
      drawRef.current = null;
    };
  }, [renderer, inner]);

  useEffect(() => {
    if (!active) return;
    return renderer.animate((dt) => {
      const { state: s, level } = live.current;
      const boost = s === "listening" ? Math.min(1, level) * 4 : 0;
      sim.current!.time += dt * (SPEED[s] + boost);
      drawRef.current?.();
    });
  }, [active, renderer]);

  return (
    <span className={drawn ? "voice-orb-well" : "voice-orb-well fallback"}>
      <canvas ref={canvasRef} />
    </span>
  );
}

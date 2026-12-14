import { AlertTriangle, CheckCircle2, CircleDot, KeyRound, XCircle } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import type { AuditEvent, Turn } from "../api";
import { describe, type Verdict } from "../events";
import { AUTH_LEVELS, language, ms, time } from "../format";

export function Panel(props: { title: ReactNode; actions?: ReactNode; flush?: boolean; children: ReactNode; id?: string }) {
  return (
    <section className="panel" aria-labelledby={props.id}>
      <header className="panel-head">
        <h2 id={props.id}>{props.title}</h2>
        {props.actions}
      </header>
      <div className={props.flush ? "panel-body flush" : "panel-body"}>{props.children}</div>
    </section>
  );
}

export function Empty(props: { title: string; art?: ReactNode; children?: ReactNode }) {
  return (
    <div className="empty">
      {props.art}
      <strong>{props.title}</strong>
      {props.children}
    </div>
  );
}

const VERDICT_ICON: Record<Verdict, ReactNode> = {
  allow: <CheckCircle2 aria-hidden />,
  deny: <XCircle aria-hidden />,
  verify: <KeyRound aria-hidden />,
  info: <CircleDot aria-hidden />,
};
const VERDICT_WORD: Record<Verdict, string> = {
  allow: "Allowed",
  deny: "Refused",
  verify: "Check",
  info: "Note",
};

/** A verdict always carries an icon and a word, never colour alone. */
export function VerdictTag({ verdict, label }: { verdict: Verdict; label?: string }) {
  return (
    <span className={`tag ${verdict}`}>
      {VERDICT_ICON[verdict]}
      {label ?? VERDICT_WORD[verdict]}
    </span>
  );
}

export function AuthLadder({ level }: { level: number }) {
  return (
    <div className="ladder" role="img" aria-label={`Verification level ${level}: ${AUTH_LEVELS[level]?.name}`}>
      {AUTH_LEVELS.map((a) => (
        <div
          key={a.level}
          className={["ladder-step", a.level <= level && "reached", a.level === level && "current"].filter(Boolean).join(" ")}
        >
          <b>{a.short}</b>
          {a.name}
        </div>
      ))}
    </div>
  );
}

const SLOW_MS = 2500; // the friction threshold in docs/design/console-and-analytics.md

export function Transcript({ turns, follow = true }: { turns: Turn[]; follow?: boolean }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Scroll the box itself: scrollIntoView would also move the page under the projector.
    if (follow && box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [turns.length, follow]);
  if (!turns.length) return <Empty title="No words yet">The transcript appears here as the caller and the agent speak.</Empty>;
  return (
    <div className="transcript" aria-live="polite" ref={box}>
      {turns.map((t) => {
        const latency = t.stage_ms?.user_to_bot;
        return (
          <article key={`${t.speaker}-${t.seq}`} className={`line ${t.speaker}`}>
            <div className="who">
              <b>{t.speaker === "caller" ? "Caller" : t.speaker === "agent" ? "AU Saathi" : "Colleague"}</b>
              <span>{time(t.ts)}</span>
            </div>
            <div>
              <p className="said">{t.text}</p>
              <div className="line-meta">
                {t.language && <span>{language(t.language)}</span>}
                {latency !== undefined && (
                  <span className={latency > SLOW_MS ? "slow num" : "num"}>Replied in {ms(latency)}</span>
                )}
              </div>
            </div>
          </article>
        );
      })}
    </div>
  );
}

export function EventFeed({ events, empty }: { events: AuditEvent[]; empty?: string }) {
  const box = useRef<HTMLUListElement>(null);
  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [events.length]);
  if (!events.length) return <Empty title={empty ?? "No decisions yet"} />;
  return (
    <ul className="feed" ref={box}>
      {events.map((e) => {
        const d = describe(e);
        return (
          <li key={e.seq}>
            <span className="t">{time(e.ts)}</span>
            <div>
              <div className="what">{d.title}</div>
              {d.detail && <div className="why">{d.detail}</div>}
            </div>
            {d.verdict !== "info" ? <VerdictTag verdict={d.verdict} /> : <span />}
          </li>
        );
      })}
    </ul>
  );
}

export interface Bar {
  label: string;
  value: number;
  display?: string;
  title?: string;
}

/** Horizontal bars for one series: thin marks, a direct value label on each, no legend. */
export function BarList({ bars, max, threshold, empty }: { bars: Bar[]; max?: number; threshold?: number; empty?: string }) {
  if (!bars.length) return <Empty title={empty ?? "No data in this range"} />;
  const top = Math.max(max ?? 0, threshold ?? 0, ...bars.map((b) => b.value)) || 1;
  return (
    <div className="bars" role="list">
      {bars.map((b) => (
        <div className="bar-row" role="listitem" key={b.label} title={b.title ?? `${b.label}: ${b.display ?? b.value}`}>
          <span className="bar-label">{b.label}</span>
          <span className="bar-track">
            <span className="bar-fill" style={{ width: `${(b.value / top) * 100}%` }} />
            {threshold !== undefined && <span className="bar-threshold" style={{ left: `${(threshold / top) * 100}%` }} />}
          </span>
          <span className="bar-value">{b.display ?? b.value}</span>
        </div>
      ))}
    </div>
  );
}

export function ThresholdNote({ children }: { children: ReactNode }) {
  return (
    <p className="chart-note">
      <span className="key" aria-hidden />
      {children}
    </p>
  );
}

export function Tile(props: { value: ReactNode; label: string; note?: string }) {
  return (
    <div className="tile">
      <span className="v">{props.value}</span>
      <span className="k">{props.label}</span>
      {props.note && <span className="n">{props.note}</span>}
    </div>
  );
}

export function ErrorLine({ error }: { error: string | null }) {
  if (!error) return null;
  return (
    <p className="error-line" role="alert">
      <AlertTriangle size={14} aria-hidden style={{ verticalAlign: "-2px" }} /> {error}
    </p>
  );
}

export function Segmented<T extends string>(props: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; label: string }) {
  return (
    <div className="segmented" role="group" aria-label={props.label}>
      {props.options.map((o) => (
        <button key={o.value} type="button" aria-pressed={o.value === props.value} onClick={() => props.onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

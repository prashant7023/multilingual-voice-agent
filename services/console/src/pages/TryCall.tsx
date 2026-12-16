import { Grid3x3, Mic, MicOff, PhoneCall, PhoneOff } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { tryApi, type CallTicket, type DemoCustomer, type InteractionDetail, type LiveItem, type Sms } from "../api";
import { BrowserLine, type LineState } from "../call/line";
import { apply, CallView } from "../components/CallView";
import { ErrorLine, Panel } from "../components/ui";
import { VoiceOrb, type OrbState } from "../components/VoiceOrb";
import { SiteBar } from "../site/SiteBar";

type Phase = "idle" | "starting" | LineState;

const KEYS: [string, string][] = [
  ["1", ""],
  ["2", "ABC"],
  ["3", "DEF"],
  ["4", "GHI"],
  ["5", "JKL"],
  ["6", "MNO"],
  ["7", "PQRS"],
  ["8", "TUV"],
  ["9", "WXYZ"],
  ["*", ""],
  ["0", "+"],
  ["#", ""],
];

const TRY_CUSTOMER = [
  "What is my account balance?",
  "मेरा debit card block कर दो, खो गया है",
  "Switch off online payments on my debit card",
  "Senior citizen FD rate for one year kya hai?",
  "मुझे किसी से बात करनी है",
  "Tamil mein baat karo (then ask in Tamil)",
];
const TRY_STRANGER = [
  "Savings account kholne ke liye kya documents chahiye?",
  "What is the one-year FD rate?",
  "मेरा balance बताइए (it should refuse: it does not know you)",
  "Punjabi mein baat karo, FD rate ki hai?",
];

const UNDER_THE_HOOD = [
  ["Conversation", "What you said and what the agent said, as the bank stored it, with digits masked."],
  ["Verification", "From recognised by number (L1) to verified on the keypad (L2) and the one-time code (L3)."],
  ["Control decisions", "Every tool the agent asks for, and whether the bank allowed it, refused it or asked for a check."],
  ["Time to reply", "From the end of your sentence to the agent's first sound."],
];

const dobText = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.max(0, s % 60)).padStart(2, "0")}`;

/** `#/try?c=CIF0000002&go=1` from the home page: who to call as, and whether to start now. */
function fromHash(): { who: string | null; go: boolean } {
  const q = new URLSearchParams(location.hash.split("?")[1] ?? "");
  return { who: q.get("c"), go: q.get("go") === "1" };
}

export function TryCall() {
  const asked = useRef(fromHash());
  const [customers, setCustomers] = useState<DemoCustomer[]>([]);
  const [who, setWho] = useState<string>(asked.current.who ?? "CIF0000001");
  const [fresh, setFresh] = useState(true);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const [endNote, setEndNote] = useState<string | null>(null);
  const [ticket, setTicket] = useState<CallTicket | null>(null);
  const [detail, setDetail] = useState<InteractionDetail | null>(null);
  const [sms, setSms] = useState<Sms[]>([]);
  const [left, setLeft] = useState(0);
  const [muted, setMuted] = useState(false);
  const [level, setLevel] = useState(0);
  const [agentTalking, setAgentTalking] = useState(false);
  const [keypad, setKeypad] = useState(true);
  const [opened, setOpened] = useState(false);
  const openedRef = useRef(false);
  const line = useRef<BrowserLine | null>(null);
  const early = useRef<LiveItem[]>([]);
  const loading = useRef(false);
  const shown = useRef<InteractionDetail | null>(null);
  shown.current = detail;

  useEffect(() => {
    tryApi
      .customers()
      .then(setCustomers)
      .catch((e) => setError(`Could not load the test customers (${(e as Error).message}).`));
  }, []);

  // Hang up if the page is closed or left mid-call.
  useEffect(() => {
    const bye = () => line.current?.hangUp();
    window.addEventListener("pagehide", bye);
    return () => {
      window.removeEventListener("pagehide", bye);
      bye();
    };
  }, []);

  const loadRecord = useCallback(async (tk: CallTicket) => {
    if (loading.current) return;
    loading.current = true;
    try {
      const r = await tryApi.record(tk);
      if (r.record) {
        const held = early.current;
        early.current = [];
        setDetail(held.reduce(apply, r.record));
      }
    } catch {
      /* the next feed item or poll tries again */
    } finally {
      loading.current = false;
    }
  }, []);

  // The call's own feed, while there is a ticket.
  useEffect(() => {
    if (!ticket) return;
    const stop = tryApi.feed(ticket, (item) => {
      if (shown.current?.interaction.interaction_id === item.interaction_id) {
        setDetail((d) => (d ? apply(d, item) : d));
      } else {
        early.current.push(item); // merged when the record arrives
        loadRecord(ticket);
      }
      if (item.kind === "event" && item.type === "call.ended") {
        window.setTimeout(() => loadRecord(ticket), 800); // the final disposition
      }
    });
    return stop;
  }, [ticket, loadRecord]);

  // Until the record exists (the session starts just after the line opens), poll for it.
  useEffect(() => {
    if (!ticket || detail) return;
    const id = window.setInterval(() => loadRecord(ticket), 1500);
    return () => window.clearInterval(id);
  }, [ticket, detail, loadRecord]);

  // Simulated SMS to the customer's phone: one-time codes and card confirmations.
  useEffect(() => {
    if (!ticket || who === "none") return;
    const pull = () => tryApi.sms(ticket).then(setSms).catch(() => undefined);
    pull();
    if (phase !== "open" && phase !== "connecting") return;
    const id = window.setInterval(pull, 2500);
    return () => window.clearInterval(id);
  }, [ticket, who, phase]);

  // The countdown to the call's time limit.
  useEffect(() => {
    if (phase !== "open" || !ticket) return;
    const until = Date.now() + ticket.max_seconds * 1000;
    setLeft(ticket.max_seconds);
    const id = window.setInterval(() => setLeft(Math.max(0, Math.round((until - Date.now()) / 1000))), 500);
    return () => window.clearInterval(id);
  }, [phase, ticket]);

  const start = useCallback(
    async (as: string) => {
      setError(null);
      setEndNote(null);
      setDetail(null);
      setSms([]);
      early.current = [];
      if (!window.isSecureContext || !navigator.mediaDevices) {
        setError("The microphone needs a secure (https) page. Open this page over https.");
        return;
      }
      setPhase("starting");
      let tk: CallTicket;
      try {
        tk = await tryApi.call(as === "none" ? null : as, fresh);
      } catch (e) {
        setError((e as Error).message);
        setPhase("idle");
        return;
      }
      const l = new BrowserLine(tk.call_id, tk.token, {
        onState: (s, reason) => {
          setPhase(s);
          if (s === "open") {
            openedRef.current = true;
            setOpened(true);
          }
          if (s === "ended" && !openedRef.current) {
            // It never reached the agent: free the customer, and stop waiting for a record.
            tryApi.cancel(tk).catch(() => undefined);
            setTicket(null);
          }
          if (s === "ended") {
            setEndNote(reason ?? null);
            setLevel(0);
            setAgentTalking(false);
            line.current = null;
          }
        },
        onLevel: (mic, talking) => {
          setLevel(mic);
          setAgentTalking(talking);
        },
      });
      line.current = l;
      setTicket(tk);
      setMuted(false);
      setOpened(false);
      openedRef.current = false;
      try {
        await l.start();
      } catch (e) {
        const name = (e as DOMException).name;
        setError(
          name === "NotAllowedError"
            ? "The browser blocked the microphone. Allow it for this page and start again."
            : `Could not start the call (${(e as Error).message}).`,
        );
        l.hangUp();
      }
    },
    [fresh],
  );

  // Arrived from the home page's "Start a call": start at once if the browser allows audio.
  useEffect(() => {
    const { who: w, go } = asked.current;
    if (!go || !customers.length) return;
    asked.current = { who: w, go: false };
    history.replaceState(null, "", "#/try"); // a reload does not start another call
    const active = (navigator as Navigator & { userActivation?: { hasBeenActive: boolean } }).userActivation?.hasBeenActive;
    if (active !== false) start(w ?? who);
  }, [customers, start, who]);

  const person = customers.find((c) => c.id === who) ?? null;
  const inCall = phase === "connecting" || phase === "open";
  const ideas = person ? TRY_CUSTOMER : TRY_STRANGER;
  const orbState: OrbState =
    phase === "open"
      ? agentTalking
        ? "talking"
        : muted
          ? "muted"
          : "listening"
      : phase === "starting" || phase === "connecting"
        ? "connecting"
        : "idle";
  const failed = phase === "ended" && !opened;
  const title =
    phase === "starting" || phase === "connecting"
      ? "Connecting…"
      : phase === "open"
        ? agentTalking
          ? "AU Saathi is speaking"
          : muted
            ? "You are muted"
            : "Listening"
        : failed
          ? "The call did not start"
          : phase === "ended"
            ? "Call ended"
            : "Ready when you are";
  const sub =
    phase === "open"
      ? `${clock(left)} left`
      : failed
        ? (endNote ?? "Nothing was said or recorded.")
        : phase === "ended"
          ? (endNote ?? "The call has ended. Its record stays on the right.")
        : inCall
          ? "Allow the microphone if the browser asks."
          : "Pick who is calling, then start. Headphones keep the agent from hearing itself.";

  return (
    <div className="site">
      <SiteBar here="try" />
      <main className="try-main">
        <aside className="call-col" aria-label="Your call">
          <section className="call-card" aria-live="polite">
            <div className="orb-stage">
              <VoiceOrb size={168} state={orbState} level={level} />
              {/* The orb's centre: starts the call, then mutes and unmutes it. */}
              <button
                className="orb-mic"
                aria-label={phase === "open" ? (muted ? "Unmute" : "Mute") : "Start the call"}
                aria-pressed={phase === "open" ? muted : undefined}
                disabled={phase === "starting" || phase === "connecting" || (!inCall && !customers.length)}
                onClick={() => {
                  if (phase === "open") {
                    line.current?.setMuted(!muted);
                    setMuted(!muted);
                  } else if (!inCall) {
                    start(who);
                  }
                }}
              >
                {phase === "open" && muted ? <MicOff size={24} aria-hidden /> : <Mic size={24} aria-hidden />}
              </button>
            </div>
            <p className="call-title">{title}</p>
            <p className={phase === "open" ? "call-sub num" : "call-sub"}>{sub}</p>
            {inCall ? (
              <div className="call-actions">
                <button
                  className="round"
                  aria-pressed={muted}
                  aria-label={muted ? "Unmute" : "Mute"}
                  onClick={() => {
                    line.current?.setMuted(!muted);
                    setMuted(!muted);
                  }}
                >
                  {muted ? <MicOff size={20} aria-hidden /> : <Mic size={20} aria-hidden />}
                </button>
                <button className="round" aria-pressed={keypad} aria-label="Keypad" onClick={() => setKeypad((k) => !k)}>
                  <Grid3x3 size={20} aria-hidden />
                </button>
                <button className="round end" aria-label="Hang up" onClick={() => line.current?.hangUp()}>
                  <PhoneOff size={20} aria-hidden />
                </button>
              </div>
            ) : (
              <button className="btn primary big wide" onClick={() => start(who)} disabled={phase === "starting" || !customers.length}>
                <PhoneCall size={18} aria-hidden />
                {phase === "ended" && opened ? "Call again" : "Start the call"}
              </button>
            )}
            {inCall && keypad && (
              <>
                <div className="keypad" role="group" aria-label="Keypad">
                  {KEYS.map(([k, letters]) => (
                    <button key={k} className="key" aria-label={k} onClick={() => line.current?.press(k)} disabled={phase !== "open"}>
                      <span className="key-digit">{k}</span>
                      <span className="key-letters" aria-hidden>
                        {letters}
                      </span>
                    </button>
                  ))}
                </div>
                <p className="keypad-note">Keypad digits go to the bank only, never to the AI.</p>
              </>
            )}
            <ErrorLine error={error} />
          </section>

          {!inCall && (
            <Panel title="Call as">
              <div className="pick" role="radiogroup" aria-label="Call as">
                {customers.map((c) => (
                  <label key={c.id} className={who === c.id ? "pick-row on" : "pick-row"}>
                    <input type="radio" name="who" checked={who === c.id} onChange={() => setWho(c.id)} />
                    <span className="pick-name">{c.name}</span>
                    <span className="pick-meta num">{c.phone}</span>
                  </label>
                ))}
                <label className={who === "none" ? "pick-row on" : "pick-row"}>
                  <input type="radio" name="who" checked={who === "none"} onChange={() => setWho("none")} />
                  <span className="pick-name">Someone the bank does not know</span>
                  <span className="pick-meta">New customer</span>
                </label>
              </div>
              {who !== "none" && (
                <label className="check">
                  <input type="checkbox" checked={fresh} onChange={(e) => setFresh(e.target.checked)} />
                  Start from this customer's data as loaded
                </label>
              )}
            </Panel>
          )}

          {person && (
            <Panel title={`Test details for ${person.first_name}`}>
              <dl className="verify-list">
                <div>
                  <dt>Date of birth</dt>
                  <dd>
                    <span>{dobText(person.dob)}</span>
                    <kbd className="num">{person.dob_keypad}#</kbd>
                  </dd>
                </div>
                {person.debit_last4 && (
                  <div>
                    <dt>Debit card ending</dt>
                    <dd>
                      <kbd className="num">{person.debit_last4}#</kbd>
                    </dd>
                  </div>
                )}
              </dl>
              <p className="muted small-print">Type one on the keypad when asked. The digits go to the bank, never to the agent or the transcript.</p>
            </Panel>
          )}

          {person && ticket && (
            <Panel title={`Messages on ${person.first_name}'s phone`}>
              {sms.length === 0 ? (
                <p className="muted small-print">One-time codes and card alerts arrive here.</p>
              ) : (
                <ul className="sms-list">
                  {sms.map((m, i) => (
                    <li key={`${m.sent_at}-${i}`}>{m.body}</li>
                  ))}
                </ul>
              )}
            </Panel>
          )}

          <Panel title="Things to try">
            <ul className="ideas">
              {ideas.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </Panel>
        </aside>

        <section className="try-view" aria-label="What the bank sees">
          {detail ? (
            <CallView detail={detail} isLive={inCall} compact />
          ) : (
            <section className="panel hood">
              <h2 className="display-3">{inCall ? "Connecting the call…" : "Under the hood"}</h2>
              <p className="muted">Your call appears here as it happens, exactly as the bank records it.</p>
              <ol className="hood-list">
                {UNDER_THE_HOOD.map(([t, d], i) => (
                  <li key={t}>
                    <span className="step-no num">{String(i + 1).padStart(2, "0")}</span>
                    <div>
                      <strong>{t}</strong>
                      <p className="muted">{d}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </section>
          )}
        </section>
      </main>
    </div>
  );
}

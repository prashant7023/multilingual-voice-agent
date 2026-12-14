import { Mic, MicOff, PhoneCall, PhoneOff } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { tryApi, type CallTicket, type DemoCustomer, type InteractionDetail, type LiveItem, type Sms } from "../api";
import { BrowserLine, type LineState } from "../call/line";
import { apply, CallView } from "../components/CallView";
import { Empty, ErrorLine, Panel } from "../components/ui";

type Phase = "idle" | "starting" | LineState;

const KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"];

const TRY_CUSTOMER = [
  "What is my account balance?",
  "मेरा debit card block कर दो, खो गया है",
  "Switch off online payments on my debit card",
  "Senior citizen FD rate for one year kya hai?",
  "मुझे किसी से बात करनी है",
];
const TRY_STRANGER = [
  "Savings account kholne ke liye kya documents chahiye?",
  "What is the one-year FD rate?",
  "मेरा balance बताइए (the agent should refuse: it does not know you)",
];

const dobText = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.max(0, s % 60)).padStart(2, "0")}`;

export function TryCall() {
  const [customers, setCustomers] = useState<DemoCustomer[]>([]);
  const [who, setWho] = useState<string>("CIF0000001");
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
  const line = useRef<BrowserLine | null>(null);
  const early = useRef<LiveItem[]>([]);
  const loading = useRef(false);
  const shown = useRef<InteractionDetail | null>(null);
  shown.current = detail;

  useEffect(() => {
    tryApi
      .customers()
      .then(setCustomers)
      .catch((e) => setError(`Could not load the demo customers (${(e as Error).message}).`));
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

  async function start() {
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
      tk = await tryApi.call(who === "none" ? null : who, fresh);
    } catch (e) {
      setError((e as Error).message);
      setPhase("idle");
      return;
    }
    const l = new BrowserLine(tk.call_id, tk.token, {
      onState: (s, reason) => {
        setPhase(s);
        if (s === "ended") {
          setEndNote(reason ?? "The call has ended.");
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
  }

  const person = customers.find((c) => c.id === who) ?? null;
  const inCall = phase === "connecting" || phase === "open";
  const ideas = person ? TRY_CUSTOMER : TRY_STRANGER;

  return (
    <div className="try">
      <header className="try-top">
        <span className="brand-name">AU Saathi</span>
        <span className="tag outline">Simulated bank. Synthetic customers only</span>
      </header>

      <main className="try-main">
        <section className="try-side" aria-label="Your call">
          <div>
            <h1>Call the bank's voice agent</h1>
            <p className="lede">
              The same line a phone call uses, in your browser. Speak English, Hindi or a mix of both, and watch every
              check the bank makes beside the conversation.
            </p>
          </div>

          {!inCall && (
            <>
              <fieldset className="who-pick">
                <legend>Call as</legend>
                {customers.map((c) => (
                  <label key={c.id} className={who === c.id ? "who-card on" : "who-card"}>
                    <input type="radio" name="who" value={c.id} checked={who === c.id} onChange={() => setWho(c.id)} />
                    <span className="who-name">{c.name}</span>
                    <span className="who-meta num">Calling from {c.phone}</span>
                  </label>
                ))}
                <label className={who === "none" ? "who-card on" : "who-card"}>
                  <input type="radio" name="who" value="none" checked={who === "none"} onChange={() => setWho("none")} />
                  <span className="who-name">Someone the bank does not know</span>
                  <span className="who-meta">Products, rates and opening an account</span>
                </label>
              </fieldset>
              {who !== "none" && (
                <label className="check">
                  <input type="checkbox" checked={fresh} onChange={(e) => setFresh(e.target.checked)} />
                  Start with this customer's cards and settings as loaded
                </label>
              )}
              <button className="btn primary call-btn" onClick={start} disabled={phase === "starting" || !customers.length}>
                <PhoneCall size={18} aria-hidden />
                {phase === "starting" ? "Connecting…" : endNote ? "Call again" : "Start the call"}
              </button>
              <p className="muted small-print">
                Your browser will ask for the microphone. Headphones keep the agent from hearing itself. A call ends
                after 5 minutes.
              </p>
            </>
          )}

          <ErrorLine error={error} />
          {endNote && !inCall && <p className="notice">{endNote}</p>}

          {inCall && (
            <div className="line-box" aria-live="polite">
              <div className="line-status">
                <span className={phase === "open" ? "dot live" : "dot"} aria-hidden />
                <strong>
                  {phase === "connecting" ? "Connecting…" : agentTalking ? "AU Saathi is speaking" : muted ? "You are muted" : "Listening"}
                </strong>
                {phase === "open" && <span className="line-clock num">{clock(left)} left</span>}
              </div>
              <div className="meter" aria-hidden>
                <span style={{ width: `${Math.round((muted ? 0 : level) * 100)}%` }} />
              </div>
              <div className="line-actions">
                <button
                  className="btn"
                  aria-pressed={muted}
                  onClick={() => {
                    line.current?.setMuted(!muted);
                    setMuted(!muted);
                  }}
                >
                  {muted ? <MicOff size={16} aria-hidden /> : <Mic size={16} aria-hidden />}
                  {muted ? "Unmute" : "Mute"}
                </button>
                <button className="btn danger" onClick={() => line.current?.hangUp()}>
                  <PhoneOff size={16} aria-hidden />
                  Hang up
                </button>
              </div>
            </div>
          )}

          {person && (
            <Panel title={`To verify as ${person.first_name}`}>
              <dl className="verify-list">
                <div>
                  <dt>Date of birth</dt>
                  <dd>
                    {dobText(person.dob)} <kbd className="num">{person.dob_keypad}#</kbd>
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
              <p className="muted small-print">Type them on the keypad when asked. Digits go to the bank, never to the agent or the transcript.</p>
            </Panel>
          )}

          {inCall && (
            <div className="keypad" role="group" aria-label="Keypad">
              {KEYS.map((k) => (
                <button key={k} className="key num" onClick={() => line.current?.press(k)} disabled={phase !== "open"}>
                  {k}
                </button>
              ))}
            </div>
          )}

          {person && ticket && (
            <Panel title={`Messages on ${person.first_name}'s phone`}>
              {sms.length === 0 ? (
                <p className="muted small-print">One-time codes and card alerts appear here.</p>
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
        </section>

        <section className="try-view" aria-label="What the bank sees">
          {detail ? (
            <CallView detail={detail} isLive={inCall} compact />
          ) : (
            <section className="panel">
              <Empty title={inCall ? "Connecting the call…" : "Your call appears here"}>
                The transcript, the caller's verification level, every decision the bank's control layer makes before
                the agent may speak or act, and how long each reply took.
              </Empty>
            </section>
          )}
        </section>
      </main>
    </div>
  );
}

import { ArrowRight, Check, Link2, Link2Off, MessageSquareText, Siren, TriangleAlert, Undo2 } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type CardChange, type ResetState } from "../api";
import { Empty, ErrorLine, Panel } from "../components/ui";
import { dateTime, humanise, TOOL_IDS, toolName } from "../format";
import { useLive } from "../live";

type Customer = { cif_id: string; first_name: string; preferred_language: string | null };
type Binding = { phone: string; cif_id: string; expires_at: string };
type Sms = { cif_id: string; body: string; kind: string; sent_at: number };
type Fault = { mode: string; tool: string | null; remaining: number; delay_seconds: number } | null;

export function DemoControls() {
  const [tick, setTick] = useState(0); // bumped after a reset so the other panels reload
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Demo controls</h1>
          <p className="lede">Link a judge's phone to a demo customer, read the simulated SMS, break things on purpose, and reset between callers.</p>
        </div>
      </div>
      <div className="demo-grid">
        <LinkPhone tick={tick} />
        <Reset tick={tick} onDone={() => setTick((t) => t + 1)} />
        <SmsInbox tick={tick} />
        <Faults tick={tick} />
      </div>
    </>
  );
}

function LinkPhone({ tick }: { tick: number }) {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [bindings, setBindings] = useState<Binding[]>([]);
  const [phone, setPhone] = useState("");
  const [cif, setCif] = useState("CIF0000001");
  const [minutes, setMinutes] = useState(60);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api.bindings().then(setBindings).catch(() => undefined);
  }, []);
  useEffect(() => {
    api.customers().then(setCustomers).catch(() => undefined);
    load();
  }, [load, tick]);

  const submit = async (e: FormEvent, unlink = false) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (unlink) {
        const r = await api.unbind(phone);
        setResult({ ok: r.removed, text: r.removed ? `${r.phone} is unlinked.` : `${r.phone} was not linked.` });
      } else {
        const r = await api.bind(phone, cif, minutes);
        const who = customers.find((c) => c.cif_id === r.cif_id)?.first_name;
        setResult({ ok: true, text: `${r.bound} now calls in as ${who ?? r.cif_id} for ${r.minutes} minutes.` });
      }
      setPhone("");
      load();
    } catch (err) {
      setResult({ ok: false, text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel title={<Title icon={<Link2 size={18} aria-hidden />} text="Link a phone to a customer" />}>
      <form onSubmit={(e) => submit(e)} style={{ display: "grid", gap: 12 }}>
        <p className="sub" style={{ fontSize: "var(--t-sm)" }}>
          Calls from this number are then recognised as the chosen synthetic customer. The caller still verifies on the keypad.
          Only a hash of the number is stored.
        </p>
        <div className="form-row">
          <label className="field" style={{ gridColumn: "1 / -1" }}>
            Mobile number
            <input
              className="input num"
              inputMode="tel"
              autoComplete="off"
              placeholder="98XXXXXXXX"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              required
            />
          </label>
          <label className="field">
            Customer
            <select className="select" value={cif} onChange={(e) => setCif(e.target.value)}>
              {(customers.length ? customers : [{ cif_id: "CIF0000001", first_name: "", preferred_language: null }]).map((c) => (
                <option key={c.cif_id} value={c.cif_id}>
                  {c.first_name ? `${c.first_name} (${c.cif_id})` : c.cif_id}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            For
            <select className="select" value={minutes} onChange={(e) => setMinutes(Number(e.target.value))}>
              <option value={30}>30 minutes</option>
              <option value={60}>1 hour</option>
              <option value={240}>4 hours</option>
            </select>
          </label>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn primary" type="submit" disabled={busy || !phone}>
            Link phone
          </button>
          <button className="btn" type="button" disabled={busy || !phone} onClick={(e) => submit(e, true)}>
            <Link2Off size={16} aria-hidden /> Unlink this number
          </button>
        </div>
        {result && <p className={result.ok ? "notice ok" : "notice bad"} role="status">{result.text}</p>}
      </form>
      <h3 style={{ margin: "20px 0 8px" }}>Linked now</h3>
      {bindings.length === 0 ? (
        <p className="muted">No phone is linked.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Phone</th>
              <th>Customer</th>
              <th>Until</th>
            </tr>
          </thead>
          <tbody>
            {bindings.map((b) => (
              <tr key={b.phone + b.cif_id}>
                <td className="num">{b.phone}</td>
                <td className="mono">{customers.find((c) => c.cif_id === b.cif_id)?.first_name ?? b.cif_id}</td>
                <td className="num">{dateTime(b.expires_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

function SmsInbox({ tick }: { tick: number }) {
  const [items, setItems] = useState<Sms[]>([]);
  const load = useCallback(() => {
    api.sms().then(setItems).catch(() => undefined);
  }, []);
  useEffect(() => {
    load();
    const t = setInterval(load, 4000); // one-time codes are in memory, not in the audit feed
    return () => clearInterval(t);
  }, [load, tick]);
  useLive((item) => {
    if (item.kind === "event" && (item.type === "auth.challenged" || item.type === "action.executed")) load();
  });
  return (
    <Panel title={<Title icon={<MessageSquareText size={18} aria-hidden />} text="Simulated SMS inbox" />} flush>
      {items.length === 0 ? (
        <Empty title="No messages">One-time codes and card confirmations appear here instead of on a real phone.</Empty>
      ) : (
        <ul className="sms">
          {items.map((m, i) => (
            <li key={i}>
              <span className="muted" style={{ fontSize: "var(--t-xs)" }}>
                {m.kind === "otp" ? "One-time code" : "Confirmation"} · {m.cif_id} · {dateTime(new Date(m.sent_at * 1000).toISOString())}
              </span>
              <span className="body">{m.body}</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Faults({ tick }: { tick: number }) {
  const [current, setCurrent] = useState<Fault>(null);
  const [mode, setMode] = useState("slow");
  const [tool, setTool] = useState("");
  const [count, setCount] = useState(1);
  const [delay, setDelay] = useState(3);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.fault().then((r) => setCurrent(r.fault)).catch(() => undefined);
  }, []);
  useEffect(() => {
    load();
  }, [load, tick]);
  useLive((item) => {
    if (item.kind === "event" && item.type === "bank.called") load();
  });

  const arm = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.setFault({ mode, tool: tool || null, count, delay_seconds: delay });
      setError(null);
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <Panel title={<Title icon={<Siren size={18} aria-hidden />} text="Make the bank misbehave" />}>
      <form onSubmit={arm} style={{ display: "grid", gap: 12 }}>
        <p className="sub" style={{ fontSize: "var(--t-sm)" }}>
          The next bank calls are slowed or fail. The agent should say the system is not responding and claim nothing.
        </p>
        <div className="form-row">
          <label className="field">
            What happens
            <select className="select" value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="slow">Slow, then succeeds</option>
              <option value="error">Fails at once</option>
              <option value="timeout">Times out</option>
            </select>
          </label>
          <label className="field">
            To which tool
            <select className="select" value={tool} onChange={(e) => setTool(e.target.value)}>
              <option value="">Any tool</option>
              {TOOL_IDS.map((t) => (
                <option key={t} value={t}>
                  {toolName(t)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Next calls
            <input className="input num" type="number" min={1} max={20} value={count} onChange={(e) => setCount(Number(e.target.value))} />
          </label>
          {mode === "slow" && (
            <label className="field">
              Delay (s)
              <input className="input num" type="number" min={0.5} max={10} step={0.5} value={delay} onChange={(e) => setDelay(Number(e.target.value))} />
            </label>
          )}
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn danger" type="submit">
            Arm fault
          </button>
          <button className="btn" type="button" disabled={!current} onClick={() => api.clearFault().then(load)}>
            Clear
          </button>
        </div>
        <ErrorLine error={error} />
        <p className={current ? "notice bad" : "notice"} role="status">
          {current
            ? `Armed: ${current.mode} on ${current.tool ? toolName(current.tool) : "any tool"}, ${current.remaining} call(s) left.`
            : "No fault armed. The bank behaves normally."}
        </p>
      </form>
    </Panel>
  );
}

const FIELD: Record<CardChange["field"], string> = {
  status: "Card",
  ecom_on: "Online payments",
  pos_on: "Shop payments",
  atm_on: "ATM withdrawals",
};
const STATUS: Record<string, string> = {
  active: "Active",
  temp_blocked: "Blocked for now",
  perm_blocked: "Blocked for good",
};
const shown = (c: CardChange, v: string | boolean) =>
  c.field === "status" ? (STATUS[String(v)] ?? humanise(String(v))) : v ? "On" : "Off";
const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

function undoneText(u: ResetState, unlinked: boolean): string {
  const parts: string[] = [];
  if (u.cards.length) parts.push(`${count(u.cards.length, "card")} restored`);
  if (u.locks) parts.push(`${count(u.locks, "verification lock")} lifted`);
  if (u.readbacks) parts.push(`${count(u.readbacks, "read-back")} cancelled`);
  if (u.messages + u.codes) parts.push(`${count(u.messages + u.codes, "SMS", "SMS")} cleared`);
  if (u.languages) parts.push(`${count(u.languages, "remembered language")} forgotten`);
  if (u.fault) parts.push("fault cleared");
  if (unlinked && u.phones) parts.push(`${count(u.phones, "phone")} unlinked`);
  return parts.length ? `Done: ${parts.join(", ")}.` : "Done. Nothing needed changing.";
}

function Reset({ tick, onDone }: { tick: number; onDone: () => void }) {
  const [state, setState] = useState<ResetState | null>(null);
  const [unlink, setUnlink] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);

  const load = useCallback(() => {
    api.resetState().then(setState).catch((err) => setResult({ ok: false, text: (err as Error).message }));
  }, []);
  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load, tick]);
  useLive((item) => {
    if (item.kind === "event") load();
  });

  const run = async (force: boolean) => {
    setBusy(true);
    setResult(null);
    try {
      const r = await api.reset({ unlink_phones: unlink, force });
      setState(r.state);
      setResult({ ok: true, text: undoneText(r.undone, r.phones_unlinked) });
      setUnlink(false);
      onDone();
    } catch (err) {
      setResult({ ok: false, text: (err as Error).message });
      load();
    } finally {
      setBusy(false);
    }
  };

  const live = state?.live_calls ?? 0;
  const noBaseline = state?.baseline_cards === 0;
  const nothingToDo = !!state && state.clean && !(unlink && state.phones > 0);
  const others = state
    ? [
        state.locks > 0 && `Verification locked on ${count(state.locks, "customer")}`,
        state.readbacks > 0 && `${count(state.readbacks, "read-back")} waiting for a yes`,
        state.messages + state.codes > 0 && `${count(state.messages + state.codes, "simulated SMS", "simulated SMS")} in the inbox`,
        state.languages > 0 && `Reply language remembered for ${count(state.languages, "customer")}`,
        state.fault && "A fault is armed",
      ].filter((x): x is string => !!x)
    : [];

  return (
    <Panel title={<Title icon={<Undo2 size={18} aria-hidden />} text="Reset the demo customers" />}>
      <div style={{ display: "grid", gap: 12 }}>
        <p className="sub" style={{ fontSize: "var(--t-sm)" }}>
          Puts CIF0000001 to CIF0000003 back as loaded, so the next caller starts clean. Call history and the audit trail are
          kept.
        </p>
        {state === null ? (
          <p className="muted">Checking the demo customers…</p>
        ) : noBaseline ? (
          <p className="notice bad" role="status">
            No card baseline in the database yet. Run <code className="mono">uv run poe data-baseline</code> once.
          </p>
        ) : state.clean ? (
          <p className="notice ok" role="status">
            <Check size={16} aria-hidden /> Nothing differs from the loaded data.
          </p>
        ) : (
          <div className="reset-diff">
            {state.cards.length > 0 && (
              <table>
                <thead>
                  <tr>
                    <th>Customer</th>
                    <th>What</th>
                    <th>Change</th>
                  </tr>
                </thead>
                <tbody>
                  {state.cards.flatMap((card) =>
                    card.changes.map((c) => (
                      <tr key={`${card.cif_id}${card.kind}${c.field}`}>
                        <td>
                          {card.first_name}
                          <span className="card-ref">
                            {card.kind === "debit" ? "Debit" : "Credit"} card {card.last4}
                          </span>
                        </td>
                        <td>{FIELD[c.field]}</td>
                        <td>
                          <span className="change">
                            <span>{shown(c, c.now)}</span>
                            <ArrowRight size={14} aria-label="becomes" />
                            <span>{shown(c, c.was)}</span>
                          </span>
                        </td>
                      </tr>
                    )),
                  )}
                </tbody>
              </table>
            )}
            {others.length > 0 && (
              <ul className="reset-list">
                {others.map((o) => (
                  <li key={o}>{o}</li>
                ))}
              </ul>
            )}
          </div>
        )}
        {live > 0 && (
          <p className="notice warn" role="status">
            <TriangleAlert size={16} aria-hidden /> A call is in progress on a demo customer. Resetting now cancels what that
            call is waiting for.
          </p>
        )}
        {state && state.phones > 0 && (
          <label className="check">
            <input type="checkbox" checked={unlink} onChange={(e) => setUnlink(e.target.checked)} />
            Also unlink the {count(state.phones, "phone")} linked to these customers
          </label>
        )}
        <div>
          <button
            className={live > 0 ? "btn danger" : "btn primary"}
            type="button"
            disabled={busy || !state || noBaseline || nothingToDo}
            onClick={() => run(live > 0)}
          >
            <Undo2 size={16} aria-hidden /> {busy ? "Resetting…" : live > 0 ? "Reset during the live call" : "Reset demo customers"}
          </button>
        </div>
        {result && (
          <p className={result.ok ? "notice ok" : "notice bad"} role="status">
            {result.text}
          </p>
        )}
        <p className="muted" style={{ fontSize: "var(--t-xs)" }}>
          A full reload of every customer still runs from the terminal, and also unlinks every phone:{" "}
          <code className="mono">uv run poe data-load</code>
        </p>
      </div>
    </Panel>
  );
}

function Title({ icon, text }: { icon: React.ReactNode; text: string }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
      {icon}
      {text}
    </span>
  );
}

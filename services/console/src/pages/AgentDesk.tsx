import { CheckCheck, ExternalLink, PhoneIncoming } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, type Handoff, type Traffic } from "../api";
import { AuthLadder, Empty, ErrorLine, Panel, Segmented } from "../components/ui";
import { actionName, AUTH_LEVELS, dateTime, department, humanise, language } from "../format";
import { useLive } from "../live";

const STATUS: Record<string, { label: string; cls: string }> = {
  ringing: { label: "Ringing", cls: "verify" },
  accepted: { label: "With a colleague", cls: "accent" },
  resolved: { label: "Resolved", cls: "allow" },
  failed: { label: "Not answered", cls: "deny" },
  callback: { label: "Callback needed", cls: "deny" },
};

export function StatusTag({ status }: { status: string }) {
  const s = STATUS[status] ?? { label: humanise(status), cls: "" };
  return <span className={`tag ${s.cls}`}>{s.label}</span>;
}

export function AgentDesk() {
  const [traffic, setTraffic] = useState<Traffic>("real");
  const [items, setItems] = useState<Handoff[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const list = await api.handoffs(traffic);
      setItems(list);
      setSelected((cur) => (cur && list.some((h) => h.handoff_id === cur) ? cur : (list[0]?.handoff_id ?? null)));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [traffic]);

  useEffect(() => {
    load();
  }, [load]);

  useLive((item) => {
    if (item.kind === "handoff") load();
    if (item.kind === "event" && (item.type === "escalation.triggered" || item.type === "transfer.started")) {
      // A new transfer: show it first.
      api.handoffs(traffic).then((list) => {
        setItems(list);
        if (list[0]) setSelected(list[0].handoff_id);
      });
    }
  });

  const h = items.find((x) => x.handoff_id === selected) ?? null;

  const mark = async (status: "accepted" | "resolved") => {
    if (!h) return;
    setBusy(true);
    try {
      await api.setHandoff(h.handoff_id, status);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Agent desk</h1>
          <p className="lede">What a colleague sees when a transfer rings their phone, so the caller never repeats themselves.</p>
        </div>
        <Segmented
          label="Traffic"
          value={traffic}
          onChange={setTraffic}
          options={[
            { value: "real", label: "Real calls" },
            { value: "eval", label: "Eval runs" },
            { value: "all", label: "All" },
          ]}
        />
      </div>
      <ErrorLine error={error} />

      <div className="desk">
        <Panel title={`Transfers (${items.length})`} flush>
          {items.length === 0 ? (
            <Empty title="No transfers yet">Ask the agent for a person on a call and it appears here.</Empty>
          ) : (
            <ul className="queue">
              {items.map((x) => (
                <li key={x.handoff_id}>
                  <button type="button" aria-current={x.handoff_id === selected} onClick={() => setSelected(x.handoff_id)}>
                    <span className="row">
                      <b>{department(x.department)}</b>
                      <StatusTag status={x.status} />
                    </span>
                    <span className="row muted" style={{ fontSize: "var(--t-xs)" }}>
                      <span>{humanise(x.reason)}</span>
                      <span className="num">{dateTime(x.created_at)}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        {h ? (
          <Panel
            title={
              <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                <PhoneIncoming size={18} aria-hidden /> {department(h.department)}
              </span>
            }
            actions={
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button className="btn primary" disabled={busy || h.status === "accepted" || h.status === "resolved"} onClick={() => mark("accepted")}>
                  Accept call
                </button>
                <button className="btn" disabled={busy || h.status === "resolved"} onClick={() => mark("resolved")}>
                  <CheckCheck size={16} aria-hidden /> Mark resolved
                </button>
              </div>
            }
          >
            <div style={{ display: "grid", gap: "var(--s5)" }}>
              <p className="packet-summary">{h.packet.summary || "No summary given."}</p>

              <div className="record">
                <dl className="kv">
                  <dt>Customer</dt>
                  <dd>{h.packet.customer_first_name ?? "Not identified"}</dd>
                </dl>
                <dl className="kv">
                  <dt>Caller</dt>
                  <dd className="num">{h.caller_masked ?? "Withheld"}</dd>
                </dl>
                <dl className="kv">
                  <dt>Why transferred</dt>
                  <dd>{humanise(h.reason)}</dd>
                </dl>
                <dl className="kv">
                  <dt>Language</dt>
                  <dd>{language(h.packet.language)}</dd>
                </dl>
                <dl className="kv">
                  <dt>Status</dt>
                  <dd>
                    <StatusTag status={h.status} />
                  </dd>
                </dl>
              </div>

              <div>
                <h3 style={{ marginBottom: 8 }}>
                  Verification: {h.packet.verified ? "verified" : "not verified"}
                  {h.packet.auth_method && <span className="muted"> ({humanise(h.packet.auth_method.replace(":", ", "))})</span>}
                </h3>
                <AuthLadder level={Math.min(h.packet.auth_level, AUTH_LEVELS.length - 1)} />
              </div>

              <div>
                <h3 style={{ marginBottom: 8 }}>Already done on this call</h3>
                {h.packet.actions_taken.length === 0 ? (
                  <p className="muted">No card actions.</p>
                ) : (
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Action</th>
                          <th>Card</th>
                          <th>Result</th>
                          <th>Reference</th>
                        </tr>
                      </thead>
                      <tbody>
                        {h.packet.actions_taken.map((a, i) => (
                          <tr key={i}>
                            <td>{actionName(a.action)}</td>
                            <td>{humanise(a.card_kind)}</td>
                            <td>{humanise(a.status)}</td>
                            <td className="mono">{a.ref ?? "None"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div>
                <h3 style={{ marginBottom: 8 }}>Last words before the transfer</h3>
                {h.last_turns?.length ? (
                  <ul className="sms" style={{ maxHeight: "none" }}>
                    {h.last_turns.map((t, i) => (
                      <li key={i}>
                        <span className="muted" style={{ fontSize: "var(--t-xs)" }}>
                          {t.speaker === "caller" ? "Caller" : "AU Saathi"}
                        </span>
                        <span>{t.text}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">No transcript recorded.</p>
                )}
              </div>

              {h.interaction_id && (
                <a className="btn" href={`#/calls/${h.interaction_id}`} style={{ width: "fit-content", textDecoration: "none" }}>
                  <ExternalLink size={16} aria-hidden /> Full call record
                </a>
              )}
            </div>
          </Panel>
        ) : (
          items.length > 0 && <section className="panel"><Empty title="Choose a transfer" /></section>
        )}
      </div>
    </>
  );
}

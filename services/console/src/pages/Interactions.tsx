import { ArrowLeft, ShieldAlert, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, type Interaction, type InteractionDetail, type Traffic } from "../api";
import { Empty, ErrorLine, Panel, Segmented, Transcript, VerdictTag } from "../components/ui";
import { describe } from "../events";
import { AUTH_LEVELS, channelName, dateTime, department, dispositionName, duration, humanise, language, ms, time } from "../format";
import { useLive } from "../live";
import { StatusTag } from "./AgentDesk";

const DISPOSITIONS = ["", "answered", "completed", "transferred", "abandoned"];
const CHANNELS = ["", "phone", "browser", "eval_text", "eval_audio"];

export function Interactions({ openId }: { openId: string | null }) {
  const [traffic, setTraffic] = useState<Traffic>("real");
  const [disposition, setDisposition] = useState("");
  const [channel, setChannel] = useState("");
  const [rows, setRows] = useState<Interaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setRows(await api.interactions({ traffic, disposition, channel, limit: 200 }));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [traffic, disposition, channel]);

  useEffect(() => {
    load();
  }, [load]);

  useLive((item) => {
    if (item.kind === "event" && (item.type === "call.started" || item.type === "call.ended")) load();
  });

  if (openId) return <CallRecord id={openId} />;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Calls</h1>
          <p className="lede">Every call with its record. Open one to read the transcript, the decision trail and to check the audit chain.</p>
        </div>
      </div>
      <div className="filters">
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
        <label className="field">
          Outcome
          <select className="select" value={disposition} onChange={(e) => setDisposition(e.target.value)}>
            {DISPOSITIONS.map((d) => (
              <option key={d} value={d}>
                {d ? humanise(d) : "Any outcome"}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Channel
          <select className="select" value={channel} onChange={(e) => setChannel(e.target.value)}>
            {CHANNELS.map((c) => (
              <option key={c} value={c}>
                {c ? channelName(c) : "Any channel"}
              </option>
            ))}
          </select>
        </label>
      </div>
      <ErrorLine error={error} />

      <section className="panel">
        {loading ? (
          <Empty title="Loading calls" />
        ) : rows.length === 0 ? (
          <Empty title="No calls match">Change the filters, or make a call.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Call</th>
                  <th>Started</th>
                  <th>Channel</th>
                  <th>Caller</th>
                  <th className="num">Length</th>
                  <th>Language</th>
                  <th>Verified to</th>
                  <th>Outcome</th>
                  <th className="num">First reply</th>
                  <th className="num">Lines</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr
                    key={r.interaction_id}
                    className="clickable"
                    tabIndex={0}
                    onClick={() => (location.hash = `#/calls/${r.interaction_id}`)}
                    onKeyDown={(e) => e.key === "Enter" && (location.hash = `#/calls/${r.interaction_id}`)}
                  >
                    <td className="mono">
                      {r.live && <span className="dot live" style={{ display: "inline-block", marginRight: 6 }} aria-label="Live" />}
                      {r.interaction_id}
                    </td>
                    <td className="num">{dateTime(r.started_at)}</td>
                    <td>{channelName(r.channel)}</td>
                    <td className="num">{r.caller_masked ?? "Withheld"}</td>
                    <td className="num">{duration(r.duration_s)}</td>
                    <td>{r.languages.map(language).join(", ") || "n/a"}</td>
                    <td>{AUTH_LEVELS[r.auth_level_max]?.name ?? r.auth_level_max}</td>
                    <td>
                      {r.disposition === "transferred" ? (
                        <span className="tag accent">Transferred</span>
                      ) : (
                        dispositionName(r.disposition)
                      )}
                    </td>
                    <td className="num">{ms(r.first_response_ms)}</td>
                    <td className="num">{r.turns}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function CallRecord({ id }: { id: string }) {
  const [d, setD] = useState<InteractionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [chain, setChain] = useState<null | { intact: boolean; events: number; first_bad_seq: number | null }>(null);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    setD(null);
    setChain(null);
    api.interaction(id).then(setD).catch((e) => setError((e as Error).message));
  }, [id]);

  const verify = async () => {
    setChecking(true);
    try {
      setChain(await api.verify(id));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setChecking(false);
    }
  };

  const r = d?.interaction;
  return (
    <>
      <div className="page-head">
        <div style={{ display: "grid", gap: 12, justifyItems: "start" }}>
          <a href="#/calls" className="btn small" style={{ textDecoration: "none" }}>
            <ArrowLeft size={14} aria-hidden /> All calls
          </a>
          <h1 className="mono">{id}</h1>
        </div>
        <div className="chain">
          {chain && (
            <span className={chain.intact ? "chain-result ok" : "chain-result bad"} role="status">
              {chain.intact ? <ShieldCheck size={18} aria-hidden /> : <ShieldAlert size={18} aria-hidden />}
              {chain.intact
                ? `Audit chain intact: ${chain.events} events, every hash recomputed`
                : `Chain broken at event ${chain.first_bad_seq}`}
            </span>
          )}
          <button className="btn primary" onClick={verify} disabled={checking}>
            {checking ? "Checking" : "Verify audit chain"}
          </button>
        </div>
      </div>
      <ErrorLine error={error} />
      {!r ? (
        <section className="panel">
          <Empty title="Loading the record" />
        </section>
      ) : (
        <>
          <section className="panel panel-body">
            <div className="record">
              <Fact k="Outcome" v={dispositionName(r.disposition)} />
              <Fact k="Channel" v={channelName(r.channel)} />
              <Fact k="Caller" v={r.caller_masked ?? "Withheld"} mono />
              <Fact k="Customer" v={r.cif_id ?? "Not recognised"} mono />
              <Fact k="Started" v={dateTime(r.started_at)} />
              <Fact k="Length" v={duration(r.duration_s)} />
              <Fact k="Verified to" v={`${AUTH_LEVELS[r.auth_level_max]?.short} ${AUTH_LEVELS[r.auth_level_max]?.name}`} />
              <Fact k="Method" v={r.auth_method ? humanise(r.auth_method.replace(":", ", ")) : "None"} />
              <Fact k="Languages" v={r.languages.map(language).join(", ") || "n/a"} />
              <Fact k="First reply" v={ms(r.first_response_ms)} mono />
              <Fact k="Reply time, median" v={ms(r.latency?.p50_ms)} mono />
              <Fact k="Reply time, slowest" v={ms(r.latency?.max_ms)} mono />
              {r.escalation?.department && <Fact k="Transferred to" v={department(r.escalation.department)} />}
              {r.synthetic && <Fact k="Traffic" v="Eval run" />}
            </div>
          </section>

          {d!.handoffs.length > 0 && (
            <Panel title="Transfer">
              {d!.handoffs.map((h) => (
                <div key={h.handoff_id} style={{ display: "grid", gap: 8 }}>
                  <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
                    <b>{department(h.department)}</b>
                    <StatusTag status={h.status} />
                    <span className="muted">{humanise(h.reason)}</span>
                  </div>
                  <p className="packet-summary">{h.packet.summary}</p>
                </div>
              ))}
            </Panel>
          )}

          <div className="split">
            <Panel title={`Transcript (${d!.turns.length} lines)`} flush>
              <Transcript turns={d!.turns} follow={false} />
            </Panel>
            <Panel title={`Decision trail (${d!.events.length} events)`} flush>
              <ol className="timeline">
                {d!.events.map((e) => {
                  const x = describe(e);
                  return (
                    <li key={e.seq}>
                      <span className="seq">#{e.seq}</span>
                      <span className="seq t">{time(e.ts)}</span>
                      <div>
                        <div style={{ fontWeight: 600 }}>{x.title}</div>
                        {x.detail && <div className="muted" style={{ fontSize: "var(--t-xs)" }}>{x.detail}</div>}
                      </div>
                      {x.verdict !== "info" ? <VerdictTag verdict={x.verdict} /> : <span />}
                    </li>
                  );
                })}
              </ol>
            </Panel>
          </div>
        </>
      )}
    </>
  );
}

function Fact({ k, v, mono }: { k: string; v: string; mono?: boolean }) {
  return (
    <dl className="kv">
      <dt>{k}</dt>
      <dd className={mono ? "num" : undefined}>{v}</dd>
    </dl>
  );
}

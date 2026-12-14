import { useCallback, useEffect, useState } from "react";
import { api, type Traffic } from "../api";
import { BarList, Empty, ErrorLine, Panel, Segmented, ThresholdNote, Tile, type Bar } from "../components/ui";
import { department, humanise, language, ms, toolName } from "../format";
import { useLive } from "../live";

type Rows = Record<string, unknown>[];
type Data = Record<string, Record<string, Rows>>;
const PANELS = ["outcomes", "escalations", "verification", "actions", "language", "latency", "controls"];

const num = (v: unknown) => (v === null || v === undefined ? 0 : Number(v));
const pct = (a: number, b: number) => (b ? `${Math.round((a / b) * 100)}%` : "n/a");

function ordered(rows: Rows, key: string, order: [string, string][], valueKey: string): Bar[] {
  const by = new Map(rows.map((r) => [String(r[key]), num(r[valueKey])]));
  return order.map(([id, label]) => ({ label, value: by.get(id) ?? 0 }));
}

/** Several codes can mean one language (hi-IN-mixed, hinglish): one bar each. */
function mergeByLabel(bars: Bar[]): Bar[] {
  const by = new Map<string, number>();
  for (const b of bars) by.set(b.label, (by.get(b.label) ?? 0) + b.value);
  return [...by].map(([label, value]) => ({ label, value })).sort((a, b) => b.value - a.value);
}

export function Analytics() {
  const [traffic, setTraffic] = useState<Traffic>("all");
  const [days, setDays] = useState(7);
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const results = await Promise.all(PANELS.map((p) => api.panel(p, traffic, days)));
      setData(Object.fromEntries(PANELS.map((p, i) => [p, results[i] as Record<string, Rows>])));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [traffic, days]);

  useEffect(() => {
    load();
  }, [load]);

  useLive((item) => {
    if (item.kind === "event" && item.type === "call.ended") load();
  });

  const o = data?.outcomes;
  const totals = (o?.totals?.[0] ?? {}) as Record<string, unknown>;
  const calls = num(totals.calls);
  const first = (data?.latency?.first_response?.[0] ?? {}) as Record<string, unknown>;
  const perTurn = (data?.latency?.per_turn?.[0] ?? {}) as Record<string, unknown>;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Analytics</h1>
          <p className="lede">Outcomes, transfers, verification, card actions, languages, speed and refusals, straight from the audit tables.</p>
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
          <Segmented
            label="Period"
            value={String(days)}
            onChange={(v) => setDays(Number(v))}
            options={[
              { value: "1", label: "24 h" },
              { value: "7", label: "7 days" },
              { value: "30", label: "30 days" },
            ]}
          />
        </div>
      </div>
      <ErrorLine error={error} />

      {!data ? (
        <section className="panel">
          <Empty title="Loading" />
        </section>
      ) : (
        <>
          <div className="tiles">
            <Tile value={calls} label="Calls" note={traffic === "eval" ? "Eval runs only" : traffic === "real" ? "Real calls only" : "Real and eval"} />
            <Tile value={pct(num(totals.resolved), calls)} label="Resolved by the agent" note="Answered or completed" />
            <Tile value={pct(num(totals.contained), calls)} label="Kept with the agent" note="Not transferred" />
            <Tile value={ms(first.p50_ms as number | null)} label="First reply, median" note={`95th percentile ${ms(first.p95_ms as number | null)}`} />
            <Tile value={ms(perTurn.p50_ms as number | null)} label="Every reply, median" note={`${num(perTurn.turns)} replies measured`} />
          </div>

          <div className="analytics-grid">
            <Panel title="How calls ended">
              <BarList
                bars={(o?.dispositions ?? []).map((r) => ({ label: humanise(String(r.disposition)), value: num(r.calls) }))}
              />
            </Panel>

            <Panel title="Verification">
              <BarList
                bars={ordered(data.verification.funnel ?? [], "type", [
                  ["auth.challenged", "Asked to verify"],
                  ["auth.passed", "Passed"],
                  ["auth.failed", "Failed at least once"],
                  ["auth.locked", "Locked out"],
                ], "calls")}
              />
              <p className="chart-note">Calls, not attempts. One call can fail and then pass.</p>
            </Panel>

            <Panel title="Card actions">
              <BarList
                bars={ordered(data.actions.funnel ?? [], "type", [
                  ["action.prepared", "Read back to the caller"],
                  ["confirmation.received", "Caller answered"],
                  ["action.executed", "Done"],
                  ["action.failed", "Failed, nothing changed"],
                ], "events")}
              />
            </Panel>

            <Panel title="Transfers">
              {(data.escalations.by_department ?? []).length === 0 ? (
                <Empty title="No transfers in this period" />
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Desk</th>
                        <th>Reason</th>
                        <th>Status</th>
                        <th className="num">Calls</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.escalations.by_department.map((r, i) => (
                        <tr key={i}>
                          <td>{department(String(r.department))}</td>
                          <td>{humanise(String(r.reason))}</td>
                          <td>{humanise(String(r.status))}</td>
                          <td className="num">{num(r.calls)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel title="Languages">
              <BarList
                bars={mergeByLabel((data.language.by_turn ?? []).map((r) => ({ label: language(String(r.language)), value: num(r.turns) })))}
                empty="No caller lines recorded"
              />
              <p className="chart-note">Caller lines by detected language.</p>
            </Panel>

            <Panel title="Refusals and checks">
              <BarList
                bars={(data.controls.guard ?? []).map((r) => ({
                  label:
                    r.type === "guard.blocked"
                      ? "Sentences stopped"
                      : r.type === "secret.redacted"
                        ? "Secrets removed"
                        : "Errors",
                  value: num(r.events),
                }))}
                empty="No checks fired"
              />
              {(data.controls.refusals ?? []).length > 0 && (
                <div className="table-wrap" style={{ marginTop: 16 }}>
                  <table>
                    <thead>
                      <tr>
                        <th>Refused tool</th>
                        <th>Reason</th>
                        <th className="num">Times</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.controls.refusals.slice(0, 8).map((r, i) => (
                        <tr key={i}>
                          <td>{toolName(String(r.tool))}</td>
                          <td>{humanise(String(r.reason))}</td>
                          <td className="num">{num(r.events)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel title="Speed">
              <BarList
                bars={[
                  { label: "First reply, median", value: num(first.p50_ms), display: ms(first.p50_ms as number) },
                  { label: "First reply, 95th pct", value: num(first.p95_ms), display: ms(first.p95_ms as number) },
                  { label: "Every reply, median", value: num(perTurn.p50_ms), display: ms(perTurn.p50_ms as number) },
                  { label: "Every reply, 95th pct", value: num(perTurn.p95_ms), display: ms(perTurn.p95_ms as number) },
                ].filter((b) => b.value > 0)}
                threshold={2500}
                empty="No replies measured (text evals do not measure speech)"
              />
              <ThresholdNote>2.5 s friction threshold</ThresholdNote>
            </Panel>

            <Panel title="Unresolved needs and friction">
              <Empty title="Not measured yet">
                These two panels need the post-call summary job, which tags each request and whether it was resolved.
                It is not built yet.
              </Empty>
            </Panel>
          </div>
        </>
      )}
    </>
  );
}

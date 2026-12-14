import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type AuditEvent, type InteractionDetail, type LiveItem, type Turn } from "../api";
import { AuthLadder, BarList, Empty, ErrorLine, EventFeed, Panel, ThresholdNote, Transcript } from "../components/ui";
import { callState, FEED_TYPES } from "../events";
import { channelName, dispositionName, language, ms, time } from "../format";
import { useLive } from "../live";

const SLOW_MS = 2500;

function mergeBySeq<T extends { seq: number }>(list: T[], item: T): T[] {
  if (list.some((x) => x.seq === item.seq)) return list;
  return [...list, item].sort((a, b) => a.seq - b.seq);
}

/** Adds one live item to a call record; duplicates (already in the fetched record) are skipped. */
function apply(d: InteractionDetail, item: LiveItem): InteractionDetail {
  if (item.kind === "turn") {
    const { kind: _k, interaction_id: _i, ...turn } = item;
    return { ...d, turns: mergeBySeq<Turn>(d.turns, turn) };
  }
  if (item.kind === "event") {
    const { kind: _k, interaction_id: _i, ...event } = item;
    return { ...d, events: mergeBySeq<AuditEvent>(d.events, event) };
  }
  return d;
}

export function LiveCall() {
  const [liveIds, setLiveIds] = useState<string[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [follow, setFollow] = useState(true);
  const [detail, setDetail] = useState<InteractionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Items for the selected call that arrive while its record is still loading.
  const early = useRef<LiveItem[]>([]);

  const refreshLive = useCallback(async () => {
    const calls = await api.liveCalls();
    setLiveIds(calls.map((c) => c.interaction_id));
    return calls;
  }, []);

  // First load: the newest live call, else the most recent call of any kind.
  useEffect(() => {
    (async () => {
      try {
        const calls = await refreshLive();
        if (calls.length) setSelected(calls[0].interaction_id);
        else {
          const last = await api.interactions({ traffic: "all", limit: 1 });
          if (last.length) setSelected(last[0].interaction_id);
        }
      } catch (e) {
        setError((e as Error).message);
      }
    })();
  }, [refreshLive]);

  useEffect(() => {
    if (!selected) return;
    let stale = false;
    api
      .interaction(selected)
      .then((d) => {
        if (stale) return;
        const held = early.current.filter((i) => i.interaction_id === selected);
        early.current = [];
        setDetail(held.reduce(apply, d));
      })
      .catch((e) => !stale && setError((e as Error).message));
    return () => {
      stale = true;
    };
  }, [selected]);

  useLive((item) => {
    if (item.kind === "event" && item.type === "call.started") {
      refreshLive().catch(() => undefined);
      if (follow && item.interaction_id !== selected) {
        early.current = [item];
        setDetail(null);
        setSelected(item.interaction_id);
        return;
      }
    }
    if (item.interaction_id !== selected) return;
    if (!detail || detail.interaction.interaction_id !== selected) {
      early.current.push(item); // merged when the record arrives
      return;
    }
    setDetail((d) => (d ? apply(d, item) : d));
    if (item.kind === "event") {
      if (item.type === "call.ended") {
        refreshLive().catch(() => undefined);
        api.interaction(item.interaction_id).then(setDetail).catch(() => undefined);
      }
    }
  });

  const events = detail?.events ?? [];
  const state = useMemo(() => callState(events), [events]);
  const feed = useMemo(() => events.filter((e) => FEED_TYPES.has(e.type)), [events]);
  const replies = useMemo(
    () =>
      (detail?.turns ?? [])
        .filter((t) => t.speaker === "agent" && t.stage_ms?.user_to_bot !== undefined)
        .map((t, i) => ({
          label: `Reply ${i + 1} · ${time(t.ts)}`,
          value: t.stage_ms!.user_to_bot,
          display: ms(t.stage_ms!.user_to_bot),
        })),
    [detail],
  );

  const rec = detail?.interaction;
  const isLive = rec ? liveIds.includes(rec.interaction_id) : false;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Live call</h1>
          <p className="lede">What the caller hears, and every check the bank makes before the agent may speak or act.</p>
        </div>
        <div className="filters">
          {liveIds.length > 1 && (
            <label className="field">
              Calls in progress
              <select className="select" value={selected ?? ""} onChange={(e) => (setFollow(false), setSelected(e.target.value))}>
                {liveIds.map((id) => (
                  <option key={id} value={id}>
                    {id}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label className="toggle">
            <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} />
            Jump to each new call
          </label>
        </div>
      </div>
      <ErrorLine error={error} />

      {!rec ? (
        <section className="panel">
          <Empty title="Waiting for a call">
            Call the AU Saathi number. The call shows up here as soon as it connects.
          </Empty>
        </section>
      ) : (
        <>
          <section className="panel call-bar" aria-label="Call">
            <span className="feed-state">
              <span className={isLive ? "dot live" : "dot"} aria-hidden />
              <span className="call-id">{rec.interaction_id}</span>
            </span>
            <dl className="kv">
              <dt>Status</dt>
              <dd>{isLive ? "On the line" : dispositionName(rec.disposition)}</dd>
            </dl>
            <dl className="kv">
              <dt>Channel</dt>
              <dd>{channelName(rec.channel)}</dd>
            </dl>
            <dl className="kv">
              <dt>Caller</dt>
              <dd className="num">{rec.caller_masked ?? "Withheld"}</dd>
            </dl>
            <dl className="kv">
              <dt>Started</dt>
              <dd className="num">{time(rec.started_at)}</dd>
            </dl>
            {rec.synthetic && <span className="tag outline">Eval traffic</span>}
          </section>

          <div className="live-grid">
            <Panel title="Conversation" flush>
              <Transcript turns={detail!.turns} />
            </Panel>

            <div className="stack">
              <Panel title="Caller and verification">
                <AuthLadder level={state.authLevel} />
                <dl className="facts">
                  <div className="kv">
                    <dt>Reply language</dt>
                    <dd>{language(state.language ?? [...(detail?.turns ?? [])].reverse().find((t) => t.speaker === "caller")?.language)}</dd>
                  </div>
                  <div className="kv">
                    <dt>Sentences stopped by checks</dt>
                    <dd className="num">{state.blocked}</dd>
                  </div>
                  <div className="kv wide">
                    <dt>Waiting for the caller's yes</dt>
                    <dd>{state.pending ?? "Nothing pending"}</dd>
                  </div>
                  {state.transfer && (
                    <div className="kv wide">
                      <dt>Transfer</dt>
                      <dd>{state.transfer}</dd>
                    </div>
                  )}
                </dl>
              </Panel>

              <Panel title="Control decisions" flush>
                <EventFeed events={feed} />
              </Panel>

              <Panel title="Time to reply">
                <BarList bars={replies} threshold={SLOW_MS} empty="No replies measured yet" />
                {replies.length > 0 && <ThresholdNote>2.5 s: slower replies count as friction</ThresholdNote>}
              </Panel>
            </div>
          </div>
        </>
      )}
    </>
  );
}

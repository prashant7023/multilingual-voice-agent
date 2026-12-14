import { useMemo } from "react";
import type { AuditEvent, InteractionDetail, LiveItem, Turn } from "../api";
import { callState, FEED_TYPES } from "../events";
import { channelName, dispositionName, language, ms, time } from "../format";
import { AuthLadder, BarList, EventFeed, Panel, ThresholdNote, Transcript } from "./ui";
import { VoiceOrb } from "./VoiceOrb";

const SLOW_MS = 2500;

function mergeBySeq<T extends { seq: number }>(list: T[], item: T): T[] {
  if (list.some((x) => x.seq === item.seq)) return list;
  return [...list, item].sort((a, b) => a.seq - b.seq);
}

/** Adds one live item to a call record; duplicates (already in the fetched record) are skipped. */
export function apply(d: InteractionDetail, item: LiveItem): InteractionDetail {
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

/** One call as it happens: transcript, verification, every control decision, reply times.
 * Used by the console's live call page and by the public demo page for its own call. */
export function CallView({ detail, isLive, compact = false }: { detail: InteractionDetail; isLive: boolean; compact?: boolean }) {
  const events = detail.events;
  const state = useMemo(() => callState(events), [events]);
  const feed = useMemo(() => events.filter((e) => FEED_TYPES.has(e.type)), [events]);
  const replies = useMemo(
    () =>
      detail.turns
        .filter((t) => t.speaker === "agent" && t.stage_ms?.user_to_bot !== undefined)
        .map((t, i) => ({
          label: `Reply ${i + 1} · ${time(t.ts)}`,
          value: t.stage_ms!.user_to_bot,
          display: ms(t.stage_ms!.user_to_bot),
        })),
    [detail],
  );
  const rec = detail.interaction;

  return (
    <>
      <section className="panel call-bar" aria-label="Call">
        <span className="feed-state">
          <VoiceOrb size={28} state={isLive ? "listening" : "idle"} />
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

      <div className={compact ? "live-grid compact" : "live-grid"}>
        <Panel title="Conversation" flush>
          <Transcript turns={detail.turns} />
        </Panel>

        <div className="stack">
          <Panel title="Caller and verification">
            <AuthLadder level={state.authLevel} />
            <dl className="facts">
              <div className="kv">
                <dt>Reply language</dt>
                <dd>{language(state.language ?? [...(detail.turns)].reverse().find((t) => t.speaker === "caller")?.language)}</dd>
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
  );
}

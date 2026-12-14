import { useCallback, useEffect, useRef, useState } from "react";
import { api, type InteractionDetail, type LiveItem } from "../api";
import { apply, CallView } from "../components/CallView";
import { Empty, ErrorLine } from "../components/ui";
import { useLive } from "../live";
import { VoiceOrb } from "../components/VoiceOrb";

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
          <Empty title="Waiting for a call" art={<VoiceOrb size={112} />}>
            <span>
              Call the AU Saathi number, or start one from the <a href="#/try">call page</a>. It shows up here as soon as it
              connects.
            </span>
          </Empty>
        </section>
      ) : (
        <CallView detail={detail!} isLive={isLive} />
      )}
    </>
  );
}

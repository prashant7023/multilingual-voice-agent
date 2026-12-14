import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { openLiveFeed, type LiveItem } from "./api";

type Listener = (item: LiveItem) => void;

interface LiveCtx {
  state: "connecting" | "open" | "reconnecting";
  subscribe: (fn: Listener) => () => void;
}

const Ctx = createContext<LiveCtx | null>(null);

/** One server-sent-events connection for the whole console; pages subscribe to it. */
export function LiveProvider({ children }: { children: ReactNode }) {
  const listeners = useRef(new Set<Listener>());
  const [state, setState] = useState<LiveCtx["state"]>("connecting");
  useEffect(
    () =>
      openLiveFeed(
        (item) => listeners.current.forEach((fn) => fn(item)),
        (s) => setState(s),
      ),
    [],
  );
  const subscribe = (fn: Listener) => {
    listeners.current.add(fn);
    return () => {
      listeners.current.delete(fn);
    };
  };
  return <Ctx.Provider value={{ state, subscribe }}>{children}</Ctx.Provider>;
}

export function useLiveState() {
  return useContext(Ctx)?.state ?? "connecting";
}

/** Calls `fn` for every live item. The latest `fn` is always used, so it may close over state. */
export function useLive(fn: Listener) {
  const ctx = useContext(Ctx);
  const latest = useRef(fn);
  latest.current = fn;
  useEffect(() => ctx?.subscribe((item) => latest.current(item)), [ctx]);
}

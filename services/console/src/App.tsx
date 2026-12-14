import { BarChart3, Headset, ListOrdered, Menu, Radio, SlidersHorizontal, X } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, AuthRequired } from "./api";
import { since } from "./format";
import { LiveProvider, useLive, useLiveState } from "./live";
import { AgentDesk } from "./pages/AgentDesk";
import { Analytics } from "./pages/Analytics";
import { DemoControls } from "./pages/DemoControls";
import { Interactions } from "./pages/Interactions";
import { LiveCall } from "./pages/LiveCall";
import { TryCall } from "./pages/TryCall";

type Route = { page: "live" | "desk" | "calls" | "analytics" | "demo"; id: string | null };

function parse(hash: string): Route {
  const [, page = "live", id = null] = hash.replace(/^#/, "").split("/");
  const known = ["live", "desk", "calls", "analytics", "demo"];
  return { page: (known.includes(page) ? page : "live") as Route["page"], id: id ? decodeURIComponent(id) : null };
}

function useRoute(): Route {
  const [route, setRoute] = useState(() => parse(location.hash));
  useEffect(() => {
    const on = () => setRoute(parse(location.hash));
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return route;
}

export function App() {
  // The public demo page: no console password, no console around it.
  if (location.hash.startsWith("#/try")) return <TryCall />;
  return <Console />;
}

function Console() {
  const [auth, setAuth] = useState<"checking" | "ok" | "needed">("checking");
  useEffect(() => {
    api
      .liveCalls()
      .then(() => setAuth("ok"))
      .catch((e) => setAuth(e instanceof AuthRequired ? "needed" : "ok"));
  }, []);
  if (auth === "checking") return null;
  if (auth === "needed") return <Login onDone={() => setAuth("ok")} />;
  return (
    <LiveProvider>
      <Shell />
    </LiveProvider>
  );
}

const NAV = [
  { page: "live", label: "Live call", icon: Radio },
  { page: "desk", label: "Agent desk", icon: Headset },
  { page: "calls", label: "Calls", icon: ListOrdered },
  { page: "analytics", label: "Analytics", icon: BarChart3 },
  { page: "demo", label: "Demo controls", icon: SlidersHorizontal },
] as const;

function Shell() {
  const route = useRoute();
  const feed = useLiveState();
  const [menu, setMenu] = useState(false);
  const [waiting, setWaiting] = useState(0);

  const countWaiting = useCallback(() => {
    api
      .handoffs("real")
      .then((list) => setWaiting(list.filter((h) => h.status === "ringing" && since(h.created_at) < 1800).length))
      .catch(() => undefined);
  }, []);
  useEffect(countWaiting, [countWaiting]);
  useLive((item) => {
    if (item.kind === "handoff" || (item.kind === "event" && item.type.startsWith("transfer"))) countWaiting();
  });
  useEffect(() => setMenu(false), [route.page, route.id]);

  return (
    <div className="app">
      <header className="topbar">
        <span className="brand-name">AU Saathi console</span>
        <button className="btn menu" aria-expanded={menu} aria-controls="rail" aria-label={menu ? "Close menu" : "Open menu"} onClick={() => setMenu((m) => !m)}>
          {menu ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
        </button>
      </header>

      <nav id="rail" className={menu ? "rail open" : "rail"} aria-label="Console">
        <div className="brand">
          <span className="brand-name">AU Saathi console</span>
          <span className="brand-sub">Operations view</span>
        </div>
        <div className="nav">
          {NAV.map(({ page, label, icon: Icon }) => (
            <a key={page} href={`#/${page}`} aria-current={route.page === page ? "page" : undefined}>
              <Icon size={18} aria-hidden />
              {label}
              {page === "desk" && waiting > 0 && <span className="count" aria-label={`${waiting} waiting`}>{waiting}</span>}
            </a>
          ))}
        </div>
        <div className="rail-foot">
          <span className="simulated">Simulated data</span>
          <span>Synthetic customers only. Nothing here is real bank data.</span>
          <span className="feed-state">
            <span className={feed === "open" ? "dot on" : "dot"} aria-hidden />
            {feed === "open" ? "Live feed connected" : feed === "connecting" ? "Connecting to the live feed" : "Live feed reconnecting"}
          </span>
        </div>
      </nav>

      <main className="main">
        {route.page === "live" && <LiveCall />}
        {route.page === "desk" && <AgentDesk />}
        {route.page === "calls" && <Interactions openId={route.id} />}
        {route.page === "analytics" && <Analytics />}
        {route.page === "demo" && <DemoControls />}
      </main>
    </div>
  );
}

function Login({ onDone }: { onDone: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.login(password);
      onDone();
    } catch {
      setError("That password is not right.");
    }
  };
  return (
    <div className="login">
      <div className="login-side">
        <span className="simulated">Simulated data</span>
        <h1>AU Saathi operations console</h1>
        <p>
          Watch a call as it happens: what the caller says, every check the bank makes, each transfer and its context. All
          customers are synthetic.
        </p>
      </div>
      <form className="login-form" onSubmit={submit}>
        <h2>Sign in</h2>
        <label className="field">
          Console password
          <input className="input" type="password" autoComplete="current-password" autoFocus value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && <p className="error-line" role="alert">{error}</p>}
        <button className="btn primary" type="submit" disabled={!password}>
          Open the console
        </button>
      </form>
    </div>
  );
}

import { ArrowUpRight, BarChart3, Headset, Home as HomeIcon, ListOrdered, Menu, PhoneCall, Radio, SlidersHorizontal, X } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, AuthRequired } from "./api";
import { since } from "./format";
import { LiveProvider, useLive, useLiveState } from "./live";
import { AgentDesk } from "./pages/AgentDesk";
import { Analytics } from "./pages/Analytics";
import { DemoControls } from "./pages/DemoControls";
import { Interactions } from "./pages/Interactions";
import { LiveCall } from "./pages/LiveCall";
import { Home } from "./pages/Home";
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

/** The hash, kept in state so a link from one area to another re-renders the app. */
function useHash(): string {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const on = () => setHash(location.hash);
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash;
}

export function App() {
  // Public pages (no console password): the home page and the browser call.
  const area = useHash().replace(/^#\/?/, "").split(/[/?]/)[0];
  if (area === "" || area === "home") return <Home />;
  if (area === "try") return <TryCall />;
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
        <img className="logo" src={`${import.meta.env.BASE_URL}logo-wordmark.png`} alt="AU Sathi console" width={83} height={28} />
        <button className="btn menu" aria-expanded={menu} aria-controls="rail" aria-label={menu ? "Close menu" : "Open menu"} onClick={() => setMenu((m) => !m)}>
          {menu ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
        </button>
      </header>

      <nav id="rail" className={menu ? "rail open" : "rail"} aria-label="Console">
        <a className="brand" href="#/live">
          <img className="logo" src={`${import.meta.env.BASE_URL}logo-wordmark.png`} alt="AU Sathi" width={119} height={40} />
          <span className="brand-sub">Bank team console</span>
        </a>
        <div className="nav">
          {NAV.map(({ page, label, icon: Icon }) => (
            <a key={page} href={`#/${page}`} aria-current={route.page === page ? "page" : undefined}>
              <Icon size={18} aria-hidden />
              {label}
              {page === "desk" && waiting > 0 && <span className="count" aria-label={`${waiting} waiting`}>{waiting}</span>}
            </a>
          ))}
        </div>
        {/* The public pages, each in its own tab so the console keeps running here. */}
        <div className="nav nav-out" aria-label="Public site">
          <span className="nav-label">Public site</span>
          <a href="#/" target="_blank" rel="noopener">
            <HomeIcon size={18} aria-hidden />
            Home page
            <ArrowUpRight size={14} className="out" aria-hidden />
          </a>
          <a href="#/try" target="_blank" rel="noopener">
            <PhoneCall size={18} aria-hidden />
            Make a test call
            <ArrowUpRight size={14} className="out" aria-hidden />
          </a>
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
      <a className="wordmark" href="#/">
        <img className="logo" src={`${import.meta.env.BASE_URL}logo-wordmark.png`} alt="AU Sathi" width={107} height={36} />
      </a>
      <form className="login-form" onSubmit={submit}>
        <h1>Bank team console</h1>
        <p className="muted">Watch calls as they happen, take handoffs and check the audit chain. All customers are synthetic.</p>
        <label className="field">
          Console password
          <input className="input" type="password" autoComplete="current-password" autoFocus value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && <p className="error-line" role="alert">{error}</p>}
        <button className="btn primary big" type="submit" disabled={!password}>
          Open the console
        </button>
        <a className="site-link" href="#/">
          Back to the home page
        </a>
      </form>
    </div>
  );
}

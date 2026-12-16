import { ArrowRight, ArrowUpRight, PhoneCall } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, tryApi, type DemoCustomer } from "../api";
import { VoiceWave } from "../components/VoiceWave";
import { SiteBar } from "../site/SiteBar";

type Role = "customer" | "team";

const STEPS = [
  {
    title: "Recognised by number",
    text: "The caller's number is matched to a customer. The AI learns only that someone was recognised, never who.",
  },
  {
    title: "Verified on the keypad",
    text: "Date of birth or the card's last four digits, typed on the keypad. The digits go to the bank, never to speech recognition, the AI or the logs.",
  },
  {
    title: "Answered from the bank's data",
    text: "Balances, deposits, loans and cards come from the bank's systems. Every figure is the bank's; the AI does no arithmetic.",
  },
  {
    title: "Read back, then a yes",
    text: "Before a card is blocked, the bank's code reads the action back in full and waits for the caller's own yes, spoken or on the keypad.",
  },
  {
    title: "Done, or handed to a person",
    text: "The outcome sentence is written by the bank, with a reference. A colleague can take over with the call's summary in front of them.",
  },
];

// Decision 85: three main languages, seven in preview.
const MAIN_LANGUAGES = ["English", "हिंदी Hindi", "Hinglish"];
const PREVIEW_LANGUAGES = [
  "मराठी Marathi",
  "ਪੰਜਾਬੀ Punjabi",
  "தமிழ் Tamil",
  "తెలుగు Telugu",
  "বাংলা Bengali",
  "ગુજરાતી Gujarati",
  "ಕನ್ನಡ Kannada",
];

const CANNOT = [
  "See a session token, customer ID or full account number",
  "Decide that the caller said yes",
  "Say an action worked before the bank confirms it",
  "Work out a figure about money",
  "Hear keypad digits or one-time codes",
  "Ask for a PIN, password, CVV or OTP",
];

export function Home() {
  const [role, setRole] = useState<Role>("customer");
  return (
    <div className="site">
      <SiteBar here="home" />

      <main>
        <section className="hero">
          <div className="hero-copy">
            <h1 className="display">Banking by voice, in the language you speak.</h1>
            <p className="hero-lede">
              AU Saathi answers a bank's phone line in Hindi, English or a mix of both, and in seven more Indian
              languages on request. It checks balances, blocks cards and hands over to a person. What it may say and do is decided by the bank's own code, not by the AI.
            </p>
            <HeroWave />
            <dl className="facts-row">
              <div>
                <dt>10 Indian languages</dt>
                <dd>No menu: it follows the caller, or switches when asked</dd>
              </div>
              <div>
                <dt>Keypad verification</dt>
                <dd>Digits never reach the AI</dd>
              </div>
              <div>
                <dt>Audit before action</dt>
                <dd>Hash-chained and append-only</dd>
              </div>
            </dl>
          </div>

          <div className="entry" aria-label="Open AU Saathi">
            <div className="entry-switch" role="tablist" aria-label="Open as">
              <button role="tab" aria-selected={role === "customer"} onClick={() => setRole("customer")}>
                Customer
              </button>
              <button role="tab" aria-selected={role === "team"} onClick={() => setRole("team")}>
                Bank team
              </button>
            </div>
            {role === "customer" ? <CustomerEntry /> : <TeamEntry />}
          </div>
        </section>

        <section className="band" aria-labelledby="how">
          <div className="band-head">
            <h2 id="how" className="display-2">
              What happens on a call
            </h2>
            <p className="muted">The same steps on the phone line and in the browser.</p>
          </div>
          <ol className="steps">
            {STEPS.map((s, i) => (
              <li key={s.title}>
                <span className="step-no num">{String(i + 1).padStart(2, "0")}</span>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="band band-langs" aria-labelledby="langs">
          <div className="band-head">
            <h2 id="langs" className="display-2">
              Speak the way you speak
            </h2>
            <p className="muted">
              A phone line has no language menu. The agent starts in Hinglish and follows the caller turn by turn. For
              another language, just ask: “Tamil mein baat karo”. The same voice answers in every language.
            </p>
          </div>
          <div className="langs">
            <div>
              <h3>Main</h3>
              <p className="muted">Measured in our benchmark. Follows the caller sentence by sentence.</p>
              <ul className="lang-list">
                {MAIN_LANGUAGES.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3>Preview</h3>
              <p className="muted">
                On request, or when the bank's record names it. The bank's sentences are machine-translated; read-backs
                stay in English, and a yes is given on the keypad.
              </p>
              <ul className="lang-list">
                {PREVIEW_LANGUAGES.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        <section className="band dark" aria-labelledby="cannot">
          <div className="band-head">
            <h2 id="cannot" className="display-2">
              What the AI cannot do
            </h2>
            <p>Each rule is enforced in the bank's code, outside the AI. A clever caller cannot talk it out of them.</p>
          </div>
          <ul className="rules">
            {CANNOT.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </section>

        <section className="band band-shot" aria-labelledby="see">
          <div className="band-head">
            <h2 id="see" className="display-2">
              See every decision as it is made
            </h2>
            <p className="muted">
              Beside the conversation: the caller's verification level, each check the bank's control layer makes before
              the agent may speak or act, and how long each reply took.
            </p>
            <a className="btn primary big" href="#/try">
              <PhoneCall size={18} aria-hidden />
              Try a call
            </a>
          </div>
          <figure className="shot">
            <img src={`${import.meta.env.BASE_URL}call-view.webp`} alt="A call from the browser: transcript on the left, verification level, control decisions and reply time on the right." loading="lazy" width={944} height={924} />
            <figcaption className="muted">A real call from this site: verified on the keypad, balance read allowed by the control layer.</figcaption>
          </figure>
        </section>
      </main>

      <footer className="site-foot">
        <p>
          AU Saathi is a prototype built for the AUreka hackathon. It is not a service of AU Small Finance Bank. Every
          customer, account and card here is synthetic.
        </p>
        <a className="site-link" href="#/live" target="_blank" rel="noopener">
          Bank team console
          <ArrowUpRight size={14} aria-hidden />
        </a>
      </footer>
    </div>
  );
}

/** The voice waveform under the intro, as wide as the text column (it re-measures on resize). */
function HeroWave() {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const measure = () => setWidth(Math.min(460, Math.floor(el.clientWidth)));
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return (
    <div className="hero-wave" ref={box}>
      {width > 0 && <VoiceWave width={width} height={Math.round(Math.min(120, width * 0.24))} />}
    </div>
  );
}

function CustomerEntry() {
  const [customers, setCustomers] = useState<DemoCustomer[]>([]);
  const [who, setWho] = useState("CIF0000001");
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    tryApi
      .customers()
      .then(setCustomers)
      .catch(() => setError("Could not reach the bank just now. Try again in a moment."));
  }, []);
  return (
    <div className="entry-body" role="tabpanel">
      <p className="entry-lede">Call the agent from this browser as a test customer. Use headphones if you can.</p>
      <div className="pick" role="radiogroup" aria-label="Call as">
        {customers.map((c) => (
          <label key={c.id} className={who === c.id ? "pick-row on" : "pick-row"}>
            <input type="radio" name="home-who" checked={who === c.id} onChange={() => setWho(c.id)} />
            <span className="pick-name">{c.name}</span>
            <span className="pick-meta num">{c.phone}</span>
          </label>
        ))}
        <label className={who === "none" ? "pick-row on" : "pick-row"}>
          <input type="radio" name="home-who" checked={who === "none"} onChange={() => setWho("none")} />
          <span className="pick-name">Someone the bank does not know</span>
          <span className="pick-meta">New customer</span>
        </label>
      </div>
      {error && <p className="error-line">{error}</p>}
      <a className="btn primary big" href={`#/try?c=${who}&go=1`}>
        <PhoneCall size={18} aria-hidden />
        Start a call
      </a>
    </div>
  );
}

function TeamEntry() {
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [opened, setOpened] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.login(password);
      // The console gets its own tab; this page stays for test calls. If the browser blocks
      // the new tab, open the console here instead.
      const tab = window.open(`${location.pathname}#/live`, "_blank");
      if (tab) {
        tab.opener = null;
        setPassword("");
        setOpened(true);
      } else {
        location.hash = "#/live";
      }
    } catch {
      setError("That password is not right.");
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="entry-body" role="tabpanel" onSubmit={submit}>
      <p className="entry-lede">Watch calls live, take handoffs on the agent desk, verify the audit chain and reset the demo.</p>
      <label className="field">
        Console password
        <input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </label>
      {error && (
        <p className="error-line" role="alert">
          {error}
        </p>
      )}
      {opened && (
        <p className="entry-note" role="status">
          The console is open in a new tab. This page stays here for test calls.
        </p>
      )}
      <button className="btn primary big" type="submit" disabled={!password || busy}>
        Open the console
        <ArrowRight size={18} aria-hidden />
      </button>
    </form>
  );
}

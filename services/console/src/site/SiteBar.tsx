import { ArrowUpRight } from "lucide-react";

/** Header for the public pages (home and the call page). The console has its own rail. */
export function SiteBar({ here }: { here: "home" | "try" }) {
  return (
    <header className="site-bar">
      <a className="wordmark" href="#/" aria-label="AU Saathi, home">
        <img className="logo" src={`${import.meta.env.BASE_URL}logo-wordmark.png`} alt="AU Sathi" width={107} height={36} />
      </a>
      <nav className="site-nav" aria-label="Site">
        <span className="simulated hide-narrow">Synthetic data</span>
        {/* The console opens in its own tab, so the public pages stay open beside it. */}
        <a className="site-link" href="#/live" target="_blank" rel="noopener">
          Bank team
          <ArrowUpRight size={14} aria-hidden />
        </a>
        {here === "home" ? (
          <a className="btn primary small" href="#/try">
            Try a call
          </a>
        ) : (
          <a className="site-link" href="#/">
            Home
          </a>
        )}
      </nav>
    </header>
  );
}

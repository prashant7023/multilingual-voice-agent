// Audit events in plain words, with the verdict colour they carry on screen.
import type { AuditEvent } from "./api";
import { actionName, department, humanise, language, ms, toolName } from "./format";

export type Verdict = "allow" | "deny" | "verify" | "info";

export interface Described {
  title: string;
  detail?: string;
  verdict: Verdict;
}

const rs = (e: AuditEvent) => (e.result_summary ?? {}) as Record<string, unknown>;
const str = (v: unknown) => (v === null || v === undefined ? "" : String(v));

export function describe(e: AuditEvent): Described {
  const r = rs(e);
  switch (e.type) {
    case "call.started":
      return { title: "Call started", detail: r.recognised ? "Caller recognised from their number" : "Caller not recognised", verdict: "info" };
    case "call.ended":
      return { title: "Call ended", detail: humanise(str(r.disposition)), verdict: "info" };
    case "language.set":
      return { title: `Reply language: ${language(str(r.language))}`, verdict: "info" };
    case "tool.requested":
      return { title: `${toolName(e.tool)} requested`, detail: argsLine(e.args_masked), verdict: "info" };
    case "policy.decided": {
      const v: Verdict =
        e.decision === "allow" ? "allow" : e.decision === "deny" ? "deny" : "verify";
      const label = v === "allow" ? "allowed" : v === "deny" ? "refused" : "needs verification";
      return { title: `${toolName(e.tool)} ${label}`, detail: e.reason ? humanise(e.reason) : undefined, verdict: v };
    }
    case "bank.called":
      return { title: `Bank answered: ${toolName(e.tool)}`, detail: e.latency_ms ? ms(e.latency_ms) : undefined, verdict: "info" };
    case "auth.challenged":
      return {
        title: Array.isArray(r.factors) && (r.factors as string[]).includes("otp") ? "One-time code sent" : "Verification asked",
        detail: "On the keypad",
        verdict: "verify",
      };
    case "auth.passed":
      return { title: r.factor === "otp" ? "One-time code accepted" : "Caller verified", detail: factorLine(r), verdict: "allow" };
    case "auth.failed":
      return { title: "Verification failed", detail: [factorLine(r), r.attempt ? `attempt ${str(r.attempt)}` : ""].filter(Boolean).join(", "), verdict: "deny" };
    case "auth.locked":
      return { title: "Verification locked", detail: "Offered a colleague", verdict: "deny" };
    case "action.prepared":
      return {
        title: `Read-back: ${actionName(r.action)}`,
        detail: [str(r.card_kind) && `${str(r.card_kind)} card`, str(r.last4) && `ending ${str(r.last4)}`, str(r.channel)]
          .filter(Boolean)
          .join(", "),
        verdict: "verify",
      };
    case "confirmation.read_back":
      return { title: "Read-back heard in full", verdict: "info" };
    case "confirmation.received": {
      const reply = str(r.reply);
      const how = r.method === "keypad" ? "keypad" : "spoken";
      return {
        title: reply === "yes" ? "Caller said yes" : reply === "no" ? "Caller said no" : "Answer unclear, asked again",
        detail: `Checked by code, ${how}`,
        verdict: reply === "yes" ? "allow" : reply === "no" ? "deny" : "verify",
      };
    }
    case "action.executed":
      return { title: `Done: ${actionName(r.action)}`, detail: str(r.reference) ? `Reference ${str(r.reference)}` : undefined, verdict: "allow" };
    case "action.failed":
      return { title: "Action failed, nothing changed", detail: humanise(e.error ?? str(r.reason)), verdict: "deny" };
    case "guard.blocked":
      return { title: "Sentence stopped before speech", detail: Array.isArray(r.reasons) ? (r.reasons as string[]).map(humanise).join(", ") : undefined, verdict: "deny" };
    case "secret.redacted":
      return { title: "Secret removed from transcript", detail: Array.isArray(r.kinds) ? (r.kinds as string[]).join(", ") : undefined, verdict: "verify" };
    case "escalation.triggered":
      return { title: "Transfer requested", detail: humanise(e.reason), verdict: "info" };
    case "transfer.started":
      return {
        title: r.stage === "dialling_desk" ? "Ringing the desk" : r.stage === "desk_callback" ? "On the desk as a callback" : "Transfer started",
        detail: str(r.department) ? department(str(r.department)) : undefined,
        verdict: "info",
      };
    case "error":
      return { title: "Problem", detail: humanise(str(r.problem ?? r.stage ?? e.error)), verdict: "deny" };
    default:
      return { title: humanise(e.type), verdict: "info" };
  }
}

const FACTORS: Record<string, string> = { dob: "date of birth", debit_last4: "debit card digits", otp: "one-time code" };
function factorLine(r: Record<string, unknown>): string | undefined {
  const f = FACTORS[str(r.factor)];
  return f ? `${f}, ${str(r.method) || "keypad"}` : undefined;
}

function argsLine(args: Record<string, unknown> | undefined): string | undefined {
  if (!args) return undefined;
  const parts = Object.entries(args)
    .filter(([k, v]) => v !== null && v !== "" && k !== "summary")
    .map(([k, v]) => `${humanise(k)}: ${String(v)}`);
  return parts.length ? parts.join(" · ") : undefined;
}

/** Events worth a line in the live decision feed (the rest are on the full timeline). */
export const FEED_TYPES = new Set([
  "call.started",
  "language.set",
  "policy.decided",
  "auth.challenged",
  "auth.passed",
  "auth.failed",
  "auth.locked",
  "action.prepared",
  "confirmation.received",
  "action.executed",
  "action.failed",
  "guard.blocked",
  "secret.redacted",
  "escalation.triggered",
  "transfer.started",
  "error",
  "call.ended",
]);

export interface CallState {
  authLevel: number;
  language: string | null;
  pending: string | null;
  transfer: string | null;
  ended: string | null;
  blocked: number;
}

/** The state strip, derived only from what the control layer recorded. */
export function callState(events: AuditEvent[]): CallState {
  const s: CallState = { authLevel: 0, language: null, pending: null, transfer: null, ended: null, blocked: 0 };
  for (const e of events) {
    const r = rs(e);
    if (typeof e.auth_level === "number") s.authLevel = Math.max(s.authLevel, e.auth_level);
    if (e.type === "language.set") s.language = str(r.language) || s.language;
    if (e.type === "action.prepared") s.pending = `${actionName(r.action)}, ${str(r.card_kind)} card ending ${str(r.last4)}`;
    if (e.type === "action.executed" || e.type === "action.failed") s.pending = null;
    if (e.type === "confirmation.received" && r.reply === "no") s.pending = null;
    if (e.type === "escalation.triggered" || e.type === "transfer.started")
      s.transfer = str(r.department) ? department(str(r.department)) : s.transfer ?? "Requested";
    if (e.type === "guard.blocked") s.blocked += Number(r.count ?? 1);
    if (e.type === "call.ended") s.ended = humanise(str(r.disposition)) || "Ended";
  }
  return s;
}

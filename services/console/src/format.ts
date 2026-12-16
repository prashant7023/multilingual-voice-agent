// Labels and formatting shared by every page. Plain words, sentence case.

const LANGUAGES: Record<string, string> = {
  "en-IN": "English",
  "hi-IN": "Hindi",
  "hi-IN-mixed": "Hinglish",
  english: "English",
  hindi: "Hindi",
  hinglish: "Hinglish",
  en: "English",
  hi: "Hindi",
  // Preview languages (decision 85)
  "mr-IN": "Marathi",
  "pa-IN": "Punjabi",
  "ta-IN": "Tamil",
  "te-IN": "Telugu",
  "bn-IN": "Bengali",
  "gu-IN": "Gujarati",
  "kn-IN": "Kannada",
};
export const language = (code: string | null | undefined) =>
  code ? (LANGUAGES[code] ?? code) : "Not yet known";

export const AUTH_LEVELS = [
  { level: 0, short: "L0", name: "Anonymous" },
  { level: 1, short: "L1", name: "Recognised" },
  { level: 2, short: "L2", name: "Verified" },
  { level: 3, short: "L3", name: "Step-up" },
];

const DEPARTMENTS: Record<string, string> = {
  cards_and_fraud: "Cards and fraud",
  grievance: "Grievance",
  loans: "Loans",
  wealth: "Wealth",
  accounts: "Accounts",
  general: "Customer care",
};
export const department = (d: string) => DEPARTMENTS[d] ?? d;

export const humanise = (s: string | null | undefined) =>
  s ? (s.charAt(0).toUpperCase() + s.slice(1)).replace(/_/g, " ").toLowerCase().replace(/^./, (c) => c.toUpperCase()) : "";

const TOOLS: Record<string, string> = {
  get_rate: "Rate lookup",
  search_knowledge: "Knowledge search",
  start_verification: "Start verification",
  submit_verification: "Submit verification",
  transfer_to_human: "Transfer to a person",
  end_call: "End call",
  get_account_balance: "Account balance",
  get_fixed_deposit: "Fixed deposit",
  get_loan_details: "Loan details",
  get_credit_card: "Credit card",
  get_debit_card_status: "Debit card status",
  get_recent_transactions: "Recent transactions",
  get_relationship_summary: "Relationship summary",
  prepare_card_action: "Prepare card action",
  confirm_card_action: "Confirm card action",
  request_step_up: "One-time code",
};
export const toolName = (t: string | undefined) => (t ? (TOOLS[t] ?? humanise(t)) : "");
export const TOOL_IDS = Object.keys(TOOLS);

const ACTIONS: Record<string, string> = {
  block_temporary: "Block temporarily",
  block_permanent: "Block permanently",
  unblock: "Unblock",
  channel_off: "Switch off a channel",
  channel_on: "Switch on a channel",
};
export const actionName = (a: unknown) => (typeof a === "string" ? (ACTIONS[a] ?? humanise(a)) : "");

export const time = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false }) : "";

export const dateTime = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false })
    : "";

export const duration = (s: number | null | undefined) => {
  if (s === null || s === undefined) return "";
  const m = Math.floor(s / 60);
  return m ? `${m} min ${String(s % 60).padStart(2, "0")} s` : `${s} s`;
};

export const ms = (v: number | null | undefined) =>
  v === null || v === undefined ? "n/a" : v >= 1000 ? `${(v / 1000).toFixed(1)} s` : `${Math.round(v)} ms`;

export const channelName = (c: string) =>
  ({ phone: "Phone", browser: "Browser", eval_text: "Eval (text)", eval_audio: "Eval (audio)" })[c] ?? c;

export const dispositionName = (d: string | null) => (d ? humanise(d) : "In progress");

/** Seconds since an ISO time, for "ringing for 12 s" style labels. */
export const since = (iso: string) => Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));

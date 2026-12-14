// The bank service's console and demo API. Same origin in production (/app is served by the
// bank); proxied to :8001 by Vite in development. Everything it returns is already masked.

export class AuthRequired extends Error {}

export type CardChange = { field: "status" | "ecom_on" | "pos_on" | "atm_on"; now: string | boolean; was: string | boolean };
export type ResetState = {
  customers: string[];
  cards: { cif_id: string; first_name: string; kind: "debit" | "credit"; last4: string; changes: CardChange[] }[];
  locks: number;
  readbacks: number;
  messages: number;
  codes: number;
  languages: number;
  phones: number;
  live_calls: number;
  baseline_cards: number;
  fault: boolean;
  clean: boolean;
};

export type Traffic = "real" | "eval" | "all";

export interface Interaction {
  interaction_id: string;
  channel: string;
  caller_masked: string | null;
  cif_id: string | null;
  synthetic: boolean;
  started_at: string;
  ended_at: string | null;
  disposition: string | null;
  languages: string[];
  auth_level_max: number;
  auth_method: string | null;
  first_response_ms: number | null;
  escalation: Record<string, string> | null;
  latency: Record<string, number>;
  duration_s: number;
  live: boolean;
  turns: number;
}

export interface Turn {
  seq: number;
  ts: string;
  speaker: "caller" | "agent" | "human";
  text: string;
  language: string | null;
  stage_ms: Record<string, number> | null;
}

export interface AuditEvent {
  seq: number;
  ts: string;
  actor: string;
  type: string;
  tool?: string;
  args_masked?: Record<string, unknown>;
  decision?: string;
  reason?: string;
  auth_level?: number;
  result_summary?: Record<string, unknown>;
  latency_ms?: number;
  error?: string;
}

export interface Packet {
  verified: boolean;
  auth_level: number;
  auth_method: string | null;
  department: string;
  reason: string;
  summary: string;
  language: string | null;
  actions_taken: { action: string; card_kind: string; status: string; ref: string | null }[];
  customer_first_name: string | null;
}

export interface Handoff {
  handoff_id: string;
  department: string;
  reason: string;
  packet: Packet;
  status: string;
  created_at: string;
  accepted_at: string | null;
  resolved_at: string | null;
  interaction_id?: string;
  caller_masked?: string | null;
  channel?: string;
  languages?: string[];
  synthetic?: boolean;
  last_turns?: { speaker: string; text: string; language: string | null }[];
}

export interface InteractionDetail {
  interaction: Interaction;
  turns: Turn[];
  events: AuditEvent[];
  handoffs: Handoff[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, {
    credentials: "same-origin",
    headers: init?.body ? { "Content-Type": "application/json" } : undefined,
    ...init,
  });
  if (r.status === 401) throw new AuthRequired();
  if (!r.ok) {
    let detail = `${r.status}`;
    try {
      const body = await r.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new Error(detail);
  }
  return (r.status === 204 ? undefined : await r.json()) as T;
}

const qs = (params: Record<string, string | number | undefined | null>) => {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
};

export const api = {
  login: (password: string) =>
    request<void>("/console/login", { method: "POST", body: JSON.stringify({ password }) }),
  liveCalls: () => request<Interaction[]>("/console/live-calls"),
  interactions: (f: { traffic: Traffic; disposition?: string; channel?: string; limit?: number }) =>
    request<Interaction[]>(`/console/interactions${qs(f)}`),
  interaction: (id: string) => request<InteractionDetail>(`/console/interactions/${encodeURIComponent(id)}`),
  verify: (id: string) =>
    request<{ events: number; intact: boolean; first_bad_seq: number | null }>(
      `/console/interactions/${encodeURIComponent(id)}/verify`,
      { method: "POST" },
    ),
  handoffs: (traffic: Traffic) => request<Handoff[]>(`/console/handoffs${qs({ traffic })}`),
  setHandoff: (id: string, status: "accepted" | "resolved") =>
    request<{ status: string }>(`/console/handoffs/${id}`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),
  panel: (panel: string, traffic: Traffic, days: number) =>
    request<Record<string, Record<string, unknown>[]>>(`/console/analytics/${panel}${qs({ traffic, days })}`),
  customers: () => request<{ cif_id: string; first_name: string; preferred_language: string | null }[]>("/demo/customers"),
  bindings: () => request<{ phone: string; cif_id: string; expires_at: string }[]>("/demo/bindings"),
  bind: (phone: string, cif_id: string, minutes: number) =>
    request<{ bound: string; cif_id: string; minutes: number }>("/demo/bindings", {
      method: "POST",
      body: JSON.stringify({ phone, cif_id, minutes }),
    }),
  unbind: (phone: string) =>
    request<{ removed: boolean; phone: string }>("/demo/bindings/remove", {
      method: "POST",
      body: JSON.stringify({ phone }),
    }),
  sms: () => request<{ cif_id: string; body: string; kind: string; sent_at: number }[]>("/demo/sms"),
  fault: () => request<{ fault: null | { mode: string; tool: string | null; remaining: number; delay_seconds: number } }>("/demo/faults"),
  setFault: (body: { mode: string; tool: string | null; count: number; delay_seconds: number }) =>
    request<unknown>("/demo/faults", { method: "POST", body: JSON.stringify(body) }),
  clearFault: () => request<unknown>("/demo/faults", { method: "DELETE" }),
  resetState: () => request<ResetState>("/demo/reset"),
  reset: (body: { unlink_phones: boolean; force: boolean }) =>
    request<{ undone: ResetState; state: ResetState; phones_unlinked: boolean }>("/demo/reset", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

// --- public demo page (no console password; limited to the caller's own call) -----------

export interface DemoCustomer {
  id: string;
  name: string;
  first_name: string;
  phone: string;
  dob: string;
  dob_keypad: string;
  debit_last4: string | null;
  credit_last4: string | null;
}

export interface CallTicket {
  call_id: string;
  token: string;
  max_seconds: number;
  fresh: boolean;
}

export interface Sms {
  body: string;
  kind: string;
  sent_at: number;
}

const t = (ticket: CallTicket) => `?t=${encodeURIComponent(ticket.token)}`;

export const tryApi = {
  customers: () => request<DemoCustomer[]>("/try/customers"),
  call: (customer: string | null, fresh: boolean) =>
    request<CallTicket>("/try/call", { method: "POST", body: JSON.stringify({ customer, fresh }) }),
  record: (ticket: CallTicket) =>
    request<{ interaction_id: string | null; ended: boolean; record: InteractionDetail | null }>(
      `/try/call/${ticket.call_id}${t(ticket)}`,
    ),
  sms: (ticket: CallTicket) => request<Sms[]>(`/try/sms/${ticket.call_id}${t(ticket)}`),
  /** The call never reached the agent: free the customer at once. */
  cancel: (ticket: CallTicket) => request<void>(`/try/call/${ticket.call_id}/cancel${t(ticket)}`, { method: "POST" }),
  /** The live feed of this one call. Returns an unsubscribe function. */
  feed(ticket: CallTicket, onItem: (item: LiveItem) => void): () => void {
    const source = new EventSource(`/try/live/${ticket.call_id}${t(ticket)}`);
    const handle = (e: MessageEvent) => {
      try {
        onItem(JSON.parse(e.data) as LiveItem);
      } catch {
        /* ignore a malformed line */
      }
    };
    source.addEventListener("event", handle);
    source.addEventListener("turn", handle);
    return () => source.close();
  },
};

// --- live feed ---------------------------------------------------------------------------

export type LiveItem =
  | ({ kind: "event"; interaction_id: string } & AuditEvent)
  | ({ kind: "turn"; interaction_id: string } & Turn)
  | { kind: "handoff"; interaction_id: string; handoff_id: string; status: string };

/** One EventSource for the whole app. Returns an unsubscribe function. */
export function openLiveFeed(
  onItem: (item: LiveItem) => void,
  onState: (state: "open" | "reconnecting") => void,
): () => void {
  const source = new EventSource("/console/live", { withCredentials: true });
  const handle = (e: MessageEvent) => {
    try {
      onItem(JSON.parse(e.data) as LiveItem);
    } catch {
      /* ignore a malformed line */
    }
  };
  source.addEventListener("event", handle);
  source.addEventListener("turn", handle);
  source.addEventListener("handoff", handle);
  source.onopen = () => onState("open");
  source.onerror = () => onState("reconnecting");
  return () => source.close();
}

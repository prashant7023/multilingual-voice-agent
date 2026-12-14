"""Calls from the public demo page: one ticket per call, and the limits on an open link.

The page asks for a ticket (POST /try/call) and names a demo customer, or none for a caller
the bank does not know. The ticket's secret lets the browser open the agent's audio socket
once, and read the feed and the simulated SMS of that one call only. The agent claims the
ticket before it starts the pipeline (POST /session/web-claim); the session store then
recognises the caller as the ticket's customer, as if they had rung from their registered
number. The customer ID stays in the bank: neither the agent nor the browser sends it on.

Limits: at most MAX_LIVE calls at once, one call per demo customer at a time (two callers on
one customer would change each other's cards), MAX_SECONDS per call (the agent hangs up), and
PER_IP_PER_HOUR new calls from one address. In memory: one bank process.
"""

import hmac
import secrets
import time
import uuid
from dataclasses import dataclass, field

MAX_LIVE = 2
MAX_SECONDS = 300
PER_IP_PER_HOUR = 8
CLAIM_WITHIN = 60.0  # seconds to open the audio socket after the ticket is issued
KEEP_FOR = 3600.0  # a finished call's page can still read its record for this long


class Busy(Exception):
    """No ticket: the reason is a sentence the page shows as it is."""


@dataclass
class Ticket:
    call_id: str
    token: str
    cif_id: str | None
    client: str
    created: float = field(default_factory=time.monotonic)
    claimed: float | None = None
    ended: float | None = None
    interaction_id: str | None = None

    def live(self, now: float) -> bool:
        if self.ended is not None:
            return False
        if self.claimed is None:
            return now - self.created < CLAIM_WITHIN
        return now - self.claimed < MAX_SECONDS + 30


class WebCallDesk:
    def __init__(self) -> None:
        self._tickets: dict[str, Ticket] = {}

    def issue(self, cif_id: str | None, client: str) -> Ticket:
        now = time.monotonic()
        self._evict(now)
        live = [t for t in self._tickets.values() if t.live(now)]
        if len(live) >= MAX_LIVE:
            raise Busy(f"{MAX_LIVE} demo calls are in progress. Try again in a few minutes.")
        if cif_id and any(t.cif_id == cif_id for t in live):
            raise Busy("Someone is on a call as this customer. Pick another, or wait a little.")
        recent = [t for t in self._tickets.values()
                  if t.client == client and now - t.created < 3600]  # fmt: skip
        if len(recent) >= PER_IP_PER_HOUR:
            raise Busy(f"This address has made {PER_IP_PER_HOUR} demo calls in the last hour.")
        ticket = Ticket(str(uuid.uuid4()), secrets.token_urlsafe(24), cif_id, client)
        self._tickets[ticket.call_id] = ticket
        return ticket

    def get(self, call_id: str, token: str) -> Ticket | None:
        """The ticket, if `token` is its secret."""
        t = self._tickets.get(call_id)
        if t is None or not hmac.compare_digest(t.token, token):
            return None
        return t

    def claim(self, call_id: str, token: str) -> bool:
        """Once only, within CLAIM_WITHIN of issue, and not after a cancel."""
        t = self.get(call_id, token)
        now = time.monotonic()
        if t is None or t.claimed is not None or t.ended is not None:
            return False
        if now - t.created > CLAIM_WITHIN:
            return False
        t.claimed = now
        return True

    def cancel(self, call_id: str, token: str) -> bool:
        """The page gave up before the agent claimed the ticket (no microphone, no socket):
        free its place now rather than after CLAIM_WITHIN. A claimed call ends with its
        session instead."""
        t = self.get(call_id, token)
        if t is None or t.claimed is not None or t.ended is not None:
            return False
        t.ended = time.monotonic()
        return True

    def claimed(self, call_id: str) -> Ticket | None:
        """For the session store: the claimed ticket behind a browser call."""
        t = self._tickets.get(call_id)
        return t if t and t.claimed is not None else None

    def started(self, call_id: str, interaction_id: str) -> None:
        if t := self._tickets.get(call_id):
            t.interaction_id = interaction_id

    def ended(self, call_id: str) -> None:
        if t := self._tickets.get(call_id):
            t.ended = time.monotonic()

    def live_count(self) -> int:
        now = time.monotonic()
        return sum(1 for t in self._tickets.values() if t.live(now))

    def _evict(self, now: float) -> None:
        for key in [k for k, t in self._tickets.items() if now - t.created > KEEP_FOR]:
            del self._tickets[key]


desk = WebCallDesk()

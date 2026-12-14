"""Simulated SMS inbox for one-time codes, held in memory only.

One-time codes must never be stored (CLAUDE rules 6 and 7), so they live here for their
lifetime and the console's demo page reads them from this object. Card-status confirmations
are ordinary records in control.notifications.
"""

import time
from dataclasses import dataclass, field


@dataclass
class SimulatedSms:
    cif_id: str
    body: str
    created: float = field(default_factory=time.time)
    expires: float = 0.0


class SmsInbox:
    def __init__(self) -> None:
        self._messages: list[SimulatedSms] = []

    def send(self, cif_id: str, body: str, ttl_seconds: int) -> None:
        now = time.time()
        self._messages.append(SimulatedSms(cif_id, body, now, now + ttl_seconds))
        self._purge()

    def for_customer(self, cif_id: str | None = None) -> list[SimulatedSms]:
        self._purge()
        return [m for m in self._messages if cif_id is None or m.cif_id == cif_id]

    def clear(self, cif_ids: tuple[str, ...]) -> int:
        before = len(self._messages)
        self._messages = [m for m in self._messages if m.cif_id not in cif_ids]
        return before - len(self._messages)

    def _purge(self) -> None:
        now = time.time()
        self._messages = [m for m in self._messages if m.expires > now]


inbox = SmsInbox()

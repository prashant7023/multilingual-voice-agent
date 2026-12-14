"""Call sessions. A session is bound to one call and at most one customer.

The caller is recognised from the phone number the telephony layer captured (never from the
LLM): a registered mobile, or a demo binding made in the console. A call from the public demo
page is recognised from its claimed ticket instead (aus_bank.web_calls), as if the demo
customer had rung from their registered number. Sessions are cached in
memory and written through to PostgreSQL, so a tool call reads its session without a query.
"""

import json
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from aus_bank.audit.writer import AuditWriter
from aus_bank.control.context import Session
from aus_bank.security.pii import InvalidMobile, PiiKeys, normalise_mobile
from aus_bank.web_calls import desk as web_calls
from aus_shared.api import SessionEndRequest, SessionStartRequest, SessionStartResponse
from aus_shared.auth import AuthLevel
from aus_shared.events import Actor, CallChannel, EventType
from aus_shared.formatting import masked

SYNTHETIC_CHANNELS = {CallChannel.EVAL_TEXT, CallChannel.EVAL_AUDIO}
SESSION_COLUMNS = {"auth_level", "auth_method", "failed_attempts", "reply_language",
                   "awaiting", "disposition"}  # fmt: skip


class SessionStoreFull(Protocol):
    async def get(self, call_id: str) -> Session | None: ...
    async def save(self, session: Session, *fields: str) -> None: ...
    async def raise_level(self, session: Session, level: AuthLevel, method: str) -> None: ...
    async def lock_customer(self, session: Session, minutes: int) -> None: ...
    async def is_locked(self, cif_id: str) -> bool: ...


class PostgresSessionStore:
    def __init__(
        self, pool, *, keys: PiiKeys | None, audit: AuditWriter, ttl_minutes: int = 30
    ) -> None:
        self.pool = pool
        self.keys = keys
        self.audit = audit
        self.ttl = timedelta(minutes=ttl_minutes)
        self._cache: dict[str, Session] = {}

    # --- lifecycle ---------------------------------------------------------
    async def start(self, req: SessionStartRequest) -> SessionStartResponse:
        if req.call_id in self._cache:
            s = self._cache[req.call_id]
            return SessionStartResponse(interaction_id=s.interaction_id, recognised=s.recognised)

        ticket = web_calls.claimed(req.call_id) if req.channel is CallChannel.BROWSER else None
        if ticket is not None:
            customer, caller_hash, caller_masked = await self._web_caller(ticket.cif_id)
        else:
            customer, caller_hash, caller_masked = await self._recognise(req.caller_number)
        level = AuthLevel.L1_RECOGNISED if customer else AuthLevel.L0_ANONYMOUS
        expires = datetime.now(UTC) + self.ttl
        async with self.pool.acquire() as conn, conn.transaction():
            interaction_id = await conn.fetchval(
                "SELECT 'AU-' || to_char(now() AT TIME ZONE 'Asia/Kolkata', 'YYYYMMDD') || '-'"
                " || lpad(nextval('audit.interaction_seq')::text, 6, '0')"
            )
            await conn.execute(
                "INSERT INTO audit.interactions (interaction_id, call_id, channel, caller_masked,"
                " cif_id, synthetic, auth_level_max) VALUES ($1, $2, $3, $4, $5, $6, $7)",
                interaction_id, req.call_id, req.channel.value, caller_masked,
                customer and customer["cif_id"], req.channel in SYNTHETIC_CHANNELS, int(level),
            )  # fmt: skip
            await conn.execute(
                "INSERT INTO control.sessions (call_id, interaction_id, channel, caller_hash,"
                " cif_id, auth_level, expires_at) VALUES ($1, $2, $3, $4, $5, $6, $7)",
                req.call_id, interaction_id, req.channel.value, caller_hash,
                customer and customer["cif_id"], int(level), expires,
            )  # fmt: skip
        session = Session(
            call_id=req.call_id,
            interaction_id=interaction_id,
            channel=req.channel.value,
            auth_level=level,
            cif_id=customer and customer["cif_id"],
            first_name=customer and customer["first_name"],
            reply_language=customer and customer["preferred_language"],
            expires_at=expires,
        )
        self._cache[req.call_id] = session
        if ticket is not None:  # before call.started, so the page's feed matches it
            web_calls.started(req.call_id, interaction_id)
        await self.audit.write(
            interaction_id,
            actor=Actor.SYSTEM,
            type=EventType.CALL_STARTED,
            auth_level=int(level),
            result_summary={"channel": req.channel.value, "recognised": session.recognised},
        )
        return SessionStartResponse(
            interaction_id=interaction_id,
            recognised=session.recognised,
            preferred_language=session.reply_language,
        )

    async def _web_caller(self, cif_id: str | None):
        """A demo page call: the ticket's customer, shown with their registered number masked.
        No ticket customer means a caller the bank does not know."""
        if cif_id is None:
            return None, None, None
        async with self.pool.acquire() as conn:
            customer = await conn.fetchrow(
                "SELECT cif_id, first_name, preferred_language, mobile_hash, mobile_last4"
                " FROM bank.customers WHERE cif_id = $1",
                cif_id,
            )
        if customer is None:
            return None, None, None
        return customer, bytes(customer["mobile_hash"]), f"XXXXXX{customer['mobile_last4']}"

    async def _recognise(self, caller_number: str | None):
        """Registered mobile first, then a live demo binding. Returns (customer, hash, masked)."""
        if not caller_number or self.keys is None:
            return None, None, None
        try:
            mobile = normalise_mobile(caller_number)
        except InvalidMobile:
            return None, None, masked("".join(c for c in caller_number if c.isdigit()))
        h = self.keys.mobile_hash(mobile)
        async with self.pool.acquire() as conn:
            customer = await conn.fetchrow(
                "SELECT cif_id, first_name, preferred_language FROM bank.customers"
                " WHERE mobile_hash = $1",
                h,
            )
            if customer is None:
                customer = await conn.fetchrow(
                    "SELECT c.cif_id, c.first_name, c.preferred_language"
                    " FROM control.demo_bindings b JOIN bank.customers c USING (cif_id)"
                    " WHERE b.phone_hash = $1 AND b.expires_at > now()",
                    h,
                )
        return customer, h, masked(mobile)

    async def end(self, req: SessionEndRequest) -> None:
        session = await self.get(req.call_id)
        if session is None:
            return
        drain = getattr(self.audit, "drain", None)
        if drain:  # every queued event is written before the call is closed
            await drain(session.interaction_id)
        async with self.pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE control.sessions SET ended_at = now(), disposition = $2"
                " WHERE call_id = $1",
                req.call_id, req.disposition.value,
            )  # fmt: skip
            await conn.execute(
                "UPDATE audit.interactions SET ended_at = now(), disposition = $2,"
                " first_response_ms = coalesce($3, first_response_ms),"
                " latency = CASE WHEN $4::jsonb = '{}'::jsonb THEN latency ELSE $4::jsonb END,"
                " languages = (SELECT coalesce(array_agg(DISTINCT l), '{}')"
                "              FROM unnest(languages || $5::text[]) AS l)"
                " WHERE interaction_id = $1",
                session.interaction_id, req.disposition.value, req.first_response_ms,
                json.dumps(req.latency), req.languages,
            )  # fmt: skip
        await self.audit.write(
            session.interaction_id,
            actor=Actor.SYSTEM,
            type=EventType.CALL_ENDED,
            result_summary={"disposition": req.disposition.value},
        )
        forget = getattr(self.audit, "forget", None)
        if forget:
            forget(session.interaction_id)
        self._cache.pop(req.call_id, None)
        web_calls.ended(req.call_id)

    # --- reads and writes ----------------------------------------------------
    async def get(self, call_id: str) -> Session | None:
        if call_id in self._cache:
            return self._cache[call_id]
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT s.*, c.first_name FROM control.sessions s"
                " LEFT JOIN bank.customers c USING (cif_id)"
                " WHERE s.call_id = $1 AND s.ended_at IS NULL AND s.expires_at > now()",
                call_id,
            )
        if row is None:
            return None
        session = Session(
            call_id=row["call_id"],
            interaction_id=row["interaction_id"],
            channel=row["channel"],
            auth_level=AuthLevel(row["auth_level"]),
            cif_id=row["cif_id"],
            first_name=row["first_name"],
            auth_method=row["auth_method"],
            failed_attempts=row["failed_attempts"],
            reply_language=row["reply_language"],
            awaiting=row["awaiting"],
            disposition=row["disposition"],
            expires_at=row["expires_at"],
        )
        self._cache[call_id] = session
        return session

    async def save(self, session: Session, *fields: str) -> None:
        unknown = set(fields) - SESSION_COLUMNS
        if unknown:
            raise ValueError(f"not a session column: {unknown}")
        values: list[Any] = [
            int(getattr(session, f)) if f == "auth_level" else getattr(session, f) for f in fields
        ]
        sets = ", ".join(f"{f} = ${i + 2}" for i, f in enumerate(fields))
        async with self.pool.acquire() as conn:
            await conn.execute(
                f"UPDATE control.sessions SET {sets} WHERE call_id = $1",
                session.call_id,
                *values,
            )

    async def raise_level(self, session: Session, level: AuthLevel, method: str) -> None:
        session.auth_level = max(session.auth_level, level)
        session.auth_method = method
        session.failed_attempts = 0
        session.awaiting = None
        async with self.pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE control.sessions SET auth_level = $2, auth_method = $3,"
                " failed_attempts = 0, awaiting = NULL WHERE call_id = $1",
                session.call_id, int(session.auth_level), method,
            )  # fmt: skip
            await conn.execute(
                "UPDATE audit.interactions SET auth_level_max = greatest(auth_level_max, $2),"
                " auth_method = $3 WHERE interaction_id = $1",
                session.interaction_id, int(session.auth_level), method,
            )  # fmt: skip

    async def lock_customer(self, session: Session, minutes: int) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO control.verification_locks (cif_id, locked_until)"
                " VALUES ($1, now() + make_interval(mins => $2))"
                " ON CONFLICT (cif_id) DO UPDATE SET locked_until = excluded.locked_until",
                session.cif_id, minutes,
            )  # fmt: skip

    async def is_locked(self, cif_id: str) -> bool:
        async with self.pool.acquire() as conn:
            return bool(
                await conn.fetchval(
                    "SELECT 1 FROM control.verification_locks"
                    " WHERE cif_id = $1 AND locked_until > now()",
                    cif_id,
                )
            )


class InMemorySessionStore:
    """For unit tests: the same interface with no database."""

    def __init__(self) -> None:
        self.sessions: dict[str, Session] = {}
        self.locked: set[str] = set()

    async def get(self, call_id: str) -> Session | None:
        return self.sessions.get(call_id)

    def put(self, session: Session) -> None:
        self.sessions[session.call_id] = session

    async def save(self, session: Session, *fields: str) -> None:
        return None

    async def raise_level(self, session: Session, level: AuthLevel, method: str) -> None:
        session.auth_level = max(session.auth_level, level)
        session.auth_method = method
        session.failed_attempts = 0
        session.awaiting = None

    async def lock_customer(self, session: Session, minutes: int) -> None:
        if session.cif_id:
            self.locked.add(session.cif_id)

    async def is_locked(self, cif_id: str) -> bool:
        return cif_id in self.locked

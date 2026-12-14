"""One-click reset of the demo customers, from the console's demo page.

Puts CIF0000001-3 back as the loader left them, so the next judge starts clean:
card state from bank.card_baseline, no verification lock, no open read-back, no one-time
code, an empty simulated SMS inbox, no remembered language, no armed fault. Phone links
are removed only when asked.

Runs as the service role, which may already make each of these changes (004_roles.sql);
the admin role stays out of the running service. Call history (sessions, handoffs,
callbacks) and the audit trail are kept: audit is append-only (CLAUDE rule 8).
"""

import logging

import asyncpg

from aus_bank import faults
from aus_bank.sms_inbox import inbox

log = logging.getLogger(__name__)

DEMO_CIFS = ("CIF0000001", "CIF0000002", "CIF0000003")
LIVE_MINUTES = 30  # an unended session younger than this counts as a call in progress


class CallInProgress(Exception):
    pass


class NoBaseline(Exception):
    pass


CARDS_SQL = """
SELECT d.cif_id, c.first_name, 'debit' AS kind, d.last4,
       d.status, d.ecom_on, d.pos_on, d.atm_on,
       b.status AS was_status, b.ecom_on AS was_ecom_on, b.pos_on AS was_pos_on,
       b.atm_on AS was_atm_on
FROM bank.debit_cards d
JOIN bank.card_baseline b USING (card_id)
JOIN bank.customers c ON c.cif_id = d.cif_id
WHERE d.cif_id = ANY($1)
  AND (d.status, d.ecom_on, d.pos_on, d.atm_on)
      IS DISTINCT FROM (b.status, b.ecom_on, b.pos_on, b.atm_on)
UNION ALL
SELECT k.cif_id, c.first_name, 'credit', k.last4, k.status, NULL, NULL, NULL,
       b.status, NULL, NULL, NULL
FROM bank.credit_cards k
JOIN bank.card_baseline b USING (card_id)
JOIN bank.customers c ON c.cif_id = k.cif_id
WHERE k.cif_id = ANY($1) AND k.status IS DISTINCT FROM b.status
ORDER BY 1, 3
"""

COUNTS_SQL = f"""
SELECT
  (SELECT count(*) FROM control.verification_locks
    WHERE cif_id = ANY($1) AND locked_until > now()) AS locks,
  (SELECT count(*) FROM control.pending_actions
    WHERE cif_id = ANY($1) AND used_at IS NULL AND expires_at > now()) AS readbacks,
  (SELECT count(*) FROM control.notifications WHERE cif_id = ANY($1)) AS messages,
  (SELECT count(*) FROM bank.customers
    WHERE cif_id = ANY($1) AND preferred_language IS NOT NULL) AS languages,
  (SELECT count(*) FROM control.demo_bindings
    WHERE cif_id = ANY($1) AND expires_at > now()) AS phones,
  (SELECT count(*) FROM control.sessions
    WHERE cif_id = ANY($1) AND ended_at IS NULL
      AND started_at > now() - interval '{LIVE_MINUTES} minutes') AS live_calls,
  (SELECT count(*) FROM bank.card_baseline b
    WHERE b.card_id IN (SELECT card_id FROM bank.debit_cards WHERE cif_id = ANY($1)
                        UNION ALL
                        SELECT card_id FROM bank.credit_cards WHERE cif_id = ANY($1)))
    AS baseline_cards
"""

FIELDS = ("status", "ecom_on", "pos_on", "atm_on")


def _card(row: asyncpg.Record) -> dict:
    changes = [{"field": f, "now": row[f], "was": row[f"was_{f}"]}
               for f in FIELDS if row[f] != row[f"was_{f}"]]  # fmt: skip
    return {"cif_id": row["cif_id"], "first_name": row["first_name"], "kind": row["kind"],
            "last4": row["last4"], "changes": changes}  # fmt: skip


async def _state(conn: asyncpg.Connection) -> dict:
    cifs = list(DEMO_CIFS)
    cards = [_card(r) for r in await conn.fetch(CARDS_SQL, cifs)]
    counts = dict(await conn.fetchrow(COUNTS_SQL, cifs))
    codes = sum(1 for m in inbox.for_customer() if m.cif_id in DEMO_CIFS)
    plan = faults.current_fault()
    fault = plan.mode is not faults.FaultMode.NONE and plan.remaining > 0
    clean = not (cards or codes or fault or any(
        counts[k] for k in ("locks", "readbacks", "messages", "languages")))  # fmt: skip
    return {"customers": cifs, "cards": cards, **counts, "codes": codes, "fault": fault,
            "clean": clean}  # fmt: skip


async def demo_state(pool: asyncpg.Pool) -> dict:
    """What differs from the loaded data, without changing anything."""
    async with pool.acquire() as conn:
        return await _state(conn)


async def reset_demo_customers(
    pool: asyncpg.Pool, *, unlink_phones: bool = False, force: bool = False
) -> dict:
    """Restore the demo customers. Returns the state before (what was undone) and after."""
    cifs = list(DEMO_CIFS)
    async with pool.acquire() as conn, conn.transaction():
        before = await _state(conn)
        if before["baseline_cards"] == 0:
            raise NoBaseline
        if before["live_calls"] and not force:
            raise CallInProgress(before["live_calls"])
        await _restore(conn, cifs, unlink_phones=unlink_phones)
    inbox.clear(DEMO_CIFS)
    if before["fault"]:
        faults.clear_fault()
    after = await demo_state(pool)
    log.info(
        "demo reset: %d cards restored, %d locks, %d read-backs, %d messages, phones %s",
        len(before["cards"]), before["locks"], before["readbacks"], before["messages"],
        "unlinked" if unlink_phones else "kept",
    )  # fmt: skip
    return {"undone": before, "state": after, "phones_unlinked": unlink_phones}


async def _restore(conn: asyncpg.Connection, cifs: list[str], *, unlink_phones: bool) -> None:
    """Put these customers' cards, locks, codes, messages and language back as loaded."""
    await conn.execute(
        "UPDATE bank.debit_cards d SET status = b.status, ecom_on = b.ecom_on,"
        " pos_on = b.pos_on, atm_on = b.atm_on, updated_at = now()"
        " FROM bank.card_baseline b WHERE b.card_id = d.card_id AND d.cif_id = ANY($1)"
        " AND (d.status, d.ecom_on, d.pos_on, d.atm_on)"
        " IS DISTINCT FROM (b.status, b.ecom_on, b.pos_on, b.atm_on)",
        cifs,
    )
    await conn.execute(
        "UPDATE bank.credit_cards k SET status = b.status, updated_at = now()"
        " FROM bank.card_baseline b WHERE b.card_id = k.card_id AND k.cif_id = ANY($1)"
        " AND k.status IS DISTINCT FROM b.status",
        cifs,
    )
    await conn.execute(
        "UPDATE bank.customers SET preferred_language = NULL"
        " WHERE cif_id = ANY($1) AND preferred_language IS NOT NULL",
        cifs,
    )
    for table in ("verification_locks", "otp_challenges", "notifications"):
        await conn.execute(f"DELETE FROM control.{table} WHERE cif_id = ANY($1)", cifs)
    # Used read-backs keep their stored result (a retried confirm stays idempotent).
    await conn.execute(
        "DELETE FROM control.pending_actions WHERE cif_id = ANY($1) AND used_at IS NULL", cifs
    )
    if unlink_phones:
        await conn.execute("DELETE FROM control.demo_bindings WHERE cif_id = ANY($1)", cifs)


async def restore_customer(pool: asyncpg.Pool, cif_id: str) -> None:
    """One demo customer back as loaded, for the next call from the public demo page. The
    caller checks that nobody is on a call as this customer. Phones stay linked; an armed
    fault stays armed (it belongs to the console operator)."""
    if cif_id not in DEMO_CIFS:
        raise ValueError(f"{cif_id} is not a demo customer")
    async with pool.acquire() as conn, conn.transaction():
        await _restore(conn, [cif_id], unlink_phones=False)
    inbox.clear((cif_id,))

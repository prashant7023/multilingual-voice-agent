"""Queries against Mock AU Core Banking (SIMULATED).

Every function takes the CIF ID from the session, so a query can only ever return that
customer's rows. There is deliberately no "get customer" call: each tool reads only the
fields it needs.
"""

from typing import Any

Row = dict[str, Any]


async def list_accounts(conn, cif_id: str) -> list[Row]:
    rows = await conn.fetch(
        "SELECT account_no, slot, account_type, balance FROM bank.accounts"
        " WHERE cif_id = $1 ORDER BY slot",
        cif_id,
    )
    return [dict(r) for r in rows]


async def get_fixed_deposits(conn, cif_id: str) -> list[Row]:
    rows = await conn.fetch(
        "SELECT fd_id, principal, rate_pct, start_date, maturity_date FROM bank.fixed_deposits"
        " WHERE cif_id = $1 ORDER BY maturity_date",
        cif_id,
    )
    return [dict(r) for r in rows]


async def get_loans(conn, cif_id: str) -> list[Row]:
    rows = await conn.fetch(
        "SELECT loan_id, loan_type, outstanding, emi, emis_paid, emis_left, next_due_date"
        " FROM bank.loans WHERE cif_id = $1 ORDER BY loan_id",
        cif_id,
    )
    return [dict(r) for r in rows]


async def list_debit_cards(conn, cif_id: str) -> list[Row]:
    rows = await conn.fetch(
        "SELECT d.card_id, d.account_no, d.last4, d.card_type, d.status, d.ecom_on, d.pos_on,"
        " d.atm_on, a.account_type FROM bank.debit_cards d"
        " JOIN bank.accounts a USING (account_no) WHERE d.cif_id = $1 ORDER BY d.card_id",
        cif_id,
    )
    return [dict(r) for r in rows]


async def list_credit_cards(conn, cif_id: str) -> list[Row]:
    rows = await conn.fetch(
        "SELECT card_id, card_account_no, last4, card_type, status, outstanding, credit_limit,"
        " due_date, bill_date FROM bank.credit_cards WHERE cif_id = $1 ORDER BY card_id",
        cif_id,
    )
    return [dict(r) for r in rows]


async def recent_transactions(conn, cif_id: str, account_no: str, limit: int) -> list[Row]:
    rows = await conn.fetch(
        "SELECT txn_date, description, cr_dr, amount, product FROM bank.transactions"
        " WHERE cif_id = $1 AND account_no = $2 ORDER BY txn_date DESC, txn_id DESC LIMIT $3",
        cif_id, account_no, limit,
    )  # fmt: skip
    return [dict(r) for r in rows]


CARD_TABLES = {"debit": "bank.debit_cards", "credit": "bank.credit_cards"}
CARD_STATE_COLUMNS = {
    "debit": {"status", "ecom_on", "pos_on", "atm_on"},
    "credit": {"status"},
}


async def lock_card(conn, cif_id: str, kind: str, card_id: str) -> Row | None:
    """Read and lock the card row inside the caller's transaction."""
    columns = "card_id, last4, card_type, status" + (
        ", ecom_on, pos_on, atm_on" if kind == "debit" else ""
    )
    row = await conn.fetchrow(
        f"SELECT {columns} FROM {CARD_TABLES[kind]}"
        " WHERE cif_id = $1 AND card_id = $2 FOR UPDATE",
        cif_id, card_id,
    )  # fmt: skip
    return dict(row) if row else None


async def set_card_state(conn, cif_id: str, kind: str, card_id: str, **state: Any) -> Row:
    """Change status or channel switches and return the new row. Idempotent."""
    unknown = set(state) - CARD_STATE_COLUMNS[kind]
    if unknown:
        raise ValueError(f"cannot change {unknown} on a {kind} card")
    names = list(state)
    sets = ", ".join(f"{n} = ${i + 3}" for i, n in enumerate(names))
    row = await conn.fetchrow(
        f"UPDATE {CARD_TABLES[kind]} SET {sets}, updated_at = now()"
        " WHERE cif_id = $1 AND card_id = $2 RETURNING *",
        cif_id, card_id, *[state[n] for n in names],
    )  # fmt: skip
    if row is None:
        raise LookupError("card not found for this customer")
    return dict(row)


async def add_notification(conn, cif_id: str, call_id: str, kind: str, body: str) -> None:
    await conn.execute(
        "INSERT INTO control.notifications (cif_id, call_id, kind, body) VALUES ($1, $2, $3, $4)",
        cif_id, call_id, kind, body,
    )  # fmt: skip

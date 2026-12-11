"""Queries against the bank schema. Every function takes the customer's CIF ID from the
session, so a query can only ever return that customer's rows. Phase 3."""

from typing import Any


async def find_customer_by_mobile_hash(conn, mobile_hash: bytes) -> dict[str, Any] | None:
    raise NotImplementedError("Phase 3")


async def list_accounts(conn, cif_id: str) -> list[dict[str, Any]]:
    raise NotImplementedError("Phase 3")


async def get_fixed_deposits(conn, cif_id: str) -> list[dict[str, Any]]:
    raise NotImplementedError("Phase 3")


async def get_loans(conn, cif_id: str) -> list[dict[str, Any]]:
    raise NotImplementedError("Phase 3")


async def list_debit_cards(conn, cif_id: str) -> list[dict[str, Any]]:
    raise NotImplementedError("Phase 3")


async def list_credit_cards(conn, cif_id: str) -> list[dict[str, Any]]:
    raise NotImplementedError("Phase 3")


async def recent_transactions(conn, cif_id: str, account_no: str, limit: int) -> list[dict]:
    raise NotImplementedError("Phase 3")


async def set_card_state(conn, cif_id: str, card_kind: str, card_id: str, **state: Any) -> dict:
    """Update status or channel switches; returns the new row. Idempotent."""
    raise NotImplementedError("Phase 3")

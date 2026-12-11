"""Loads the committed workbook into Supabase and checks it: uv run poe test-db"""

import asyncpg
import pytest

from aus_bank.config import get_settings
from aus_bank.db.pool import connect_kwargs
from aus_mockdata import spec
from aus_mockdata.loader import load

pytestmark = pytest.mark.db

settings = get_settings()
ADMIN_DSN = settings.database_admin_url.get_secret_value()


@pytest.mark.skipif(not ADMIN_DSN, reason="DATABASE_ADMIN_URL not set in .env")
async def test_load_matches_the_brief_and_stays_consistent():
    report = await load()
    assert report.customers == spec.CUSTOMERS
    assert report.transactions == spec.TRANSACTIONS
    assert report.debit_cards == spec.CUSTOMERS

    conn = await asyncpg.connect(ADMIN_DSN, **connect_kwargs(ADMIN_DSN))
    try:
        orphans = await conn.fetchval(
            """
            SELECT count(*) FROM bank.transactions t WHERE NOT EXISTS (
                SELECT 1 FROM bank.accounts a
                 WHERE a.account_no = t.account_no AND a.cif_id = t.cif_id
                UNION ALL
                SELECT 1 FROM bank.fixed_deposits f
                 WHERE f.fd_id = t.account_no AND f.cif_id = t.cif_id
                UNION ALL
                SELECT 1 FROM bank.loans l
                 WHERE l.loan_id = t.account_no AND l.cif_id = t.cif_id
                UNION ALL
                SELECT 1 FROM bank.credit_cards c
                 WHERE c.card_account_no = t.account_no AND c.cif_id = t.cif_id)
            """
        )
        assert orphans == 0
        plain = await conn.fetchval(
            "SELECT count(*) FROM bank.customers"
            " WHERE position(mobile_last4::bytea in mobile_enc) > 0"
        )
        assert plain == 0
    finally:
        await conn.close()

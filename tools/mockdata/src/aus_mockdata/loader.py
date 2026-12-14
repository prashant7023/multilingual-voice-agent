"""Loads the workbook into Supabase, replacing all bank data and control-layer state.

Runs as the admin user (DATABASE_ADMIN_URL): the service's own role cannot insert bank data,
by design. Mobile numbers and dates of birth are encrypted and hashed with the same keys the
control layer uses. Audit history is left alone; it is append-only.
"""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import asyncpg

from aus_bank.config import get_settings
from aus_bank.db.pool import connect_kwargs
from aus_bank.security.pii import PiiKeys
from aus_mockdata.reader import as_date, read_workbook

RESET_SQL = """
TRUNCATE
    control.pending_actions, control.otp_challenges, control.demo_bindings,
    control.notifications, control.handoffs, control.callbacks,
    control.verification_locks, control.sessions,
    bank.transactions, bank.credit_cards, bank.debit_cards, bank.loans,
    bank.fixed_deposits, bank.accounts, bank.customers, bank.card_baseline
RESTART IDENTITY
"""


@dataclass
class LoadReport:
    customers: int
    accounts: int
    fixed_deposits: int
    loans: int
    debit_cards: int
    credit_cards: int
    transactions: int


def build_rows(path: Path | None, keys: PiiKeys) -> dict[str, list[tuple]]:
    wb = read_workbook(path)
    rows: dict[str, list[tuple]] = {
        k: []
        for k in ("customers", "accounts", "fixed_deposits", "loans", "debit_cards",
                  "credit_cards", "transactions")
    }  # fmt: skip
    owner: dict[str, tuple[str, str]] = {}  # account number -> (cif, product)

    for c in wb.customers:
        cif, mobile, dob = c["CIF_ID"], str(c["Mobile_Number"]), as_date(c["Date_of_Birth"])
        rows["customers"].append(
            (cif, c["Customer_Name"], c["Customer_Name"].split()[0],
             keys.mobile_hash(mobile), keys.encrypt(mobile), mobile[-4:],
             keys.dob_hash(dob), keys.encrypt(dob.isoformat()))
        )  # fmt: skip
        for slot in (1, 2, 3):
            number = c[f"Account_{slot}_Number"]
            if number:
                rows["accounts"].append(
                    (str(number), cif, slot, c[f"Account_{slot}_Type"],
                     Decimal(c[f"Account_{slot}_Balance"]))
                )  # fmt: skip
                owner[str(number)] = (cif, "savings")
        if c["FD_Account_Number"]:
            n = str(c["FD_Account_Number"])
            rows["fixed_deposits"].append(
                (n, cif, Decimal(c["FD_Balance"]), Decimal(c["FD_Interest_Rate"]),
                 as_date(c["FD_Start_Date"]), as_date(c["FD_Maturity_Date"]))
            )  # fmt: skip
            owner[n] = (cif, "fixed_deposit")
        if c["Loan_Account_Number"]:
            n = str(c["Loan_Account_Number"])
            rows["loans"].append(
                (n, cif, c["Loan_Type"], Decimal(c["Loan_Balance"]), Decimal(c["EMI_Amount"]),
                 int(c["EMIs_Paid"]), int(c["EMIs_Left"]), as_date(c["EMI_Due_Date"]))
            )  # fmt: skip
            owner[n] = (cif, "loan")
        account1 = str(c["Account_1_Number"])
        rows["debit_cards"].append(
            (f"DC-{cif}-1", cif, account1, str(c["Debit_Card_Last4"]),
             wb.card_mapping[c["Account_1_Type"]], "active",
             c["ECOM_Status"] == "ON", c["POS_Status"] == "ON", c["ATM_Status"] == "ON")
        )  # fmt: skip
        if c["Credit_Card_Last4"]:
            n = str(c["Credit_Card_Account_Number"])
            rows["credit_cards"].append(
                (f"CC-{cif}-1", cif, str(c["Credit_Card_Last4"]), c["Credit_Card_Type"],
                 Decimal(c["CC_Outstanding"]), Decimal(c["CC_Limit"]),
                 as_date(c["CC_Due_Date"]), as_date(c["CC_Bill_Date"]), "active", n)
            )  # fmt: skip
            owner[n] = (cif, "credit_card")

    for t in wb.transactions:
        n = str(t["Account_Number"])
        cif, product = owner[n]  # KeyError = a transaction for an unknown account
        rows["transactions"].append(
            (n, as_date(t["Transaction_Date"]), t["Description"], t["CR_DR"],
             Decimal(t["Amount"]), cif, product)
        )  # fmt: skip
    return rows


COLUMNS = {
    "customers": ("cif_id", "full_name", "first_name", "mobile_hash", "mobile_enc",
                  "mobile_last4", "dob_hash", "dob_enc"),
    "accounts": ("account_no", "cif_id", "slot", "account_type", "balance"),
    "fixed_deposits": ("fd_id", "cif_id", "principal", "rate_pct", "start_date", "maturity_date"),
    "loans": ("loan_id", "cif_id", "loan_type", "outstanding", "emi", "emis_paid", "emis_left",
              "next_due_date"),
    "debit_cards": ("card_id", "cif_id", "account_no", "last4", "card_type", "status",
                    "ecom_on", "pos_on", "atm_on"),
    "credit_cards": ("card_id", "cif_id", "last4", "card_type", "outstanding", "credit_limit",
                     "due_date", "bill_date", "status", "card_account_no"),
    "transactions": ("account_no", "txn_date", "description", "cr_dr", "amount", "cif_id",
                     "product"),
}  # fmt: skip
LOAD_ORDER = ("customers", "accounts", "fixed_deposits", "loans", "debit_cards", "credit_cards",
              "transactions")  # fmt: skip


def baseline_rows(rows: dict[str, list[tuple]]) -> list[tuple]:
    """Card state as the workbook has it: what the console's demo reset restores."""
    debit = [(r[0], "debit", r[5], r[6], r[7], r[8]) for r in rows["debit_cards"]]
    credit = [(r[0], "credit", r[8], None, None, None) for r in rows["credit_cards"]]
    return debit + credit


async def write_baseline(conn: asyncpg.Connection, rows: dict[str, list[tuple]]) -> int:
    records = baseline_rows(rows)
    await conn.execute("TRUNCATE bank.card_baseline")
    await conn.copy_records_to_table(
        "card_baseline", schema_name="bank", records=records,
        columns=("card_id", "card_kind", "status", "ecom_on", "pos_on", "atm_on"),
    )  # fmt: skip
    return len(records)


async def _admin(admin_dsn: str | None) -> asyncpg.Connection:
    dsn = admin_dsn or get_settings().database_admin_url.get_secret_value()
    if not dsn:
        raise RuntimeError("DATABASE_ADMIN_URL is not set in .env")
    return await asyncpg.connect(dsn, **connect_kwargs(dsn))


async def refresh_baseline(path: Path | None = None, admin_dsn: str | None = None) -> int:
    """Rewrite only the reset baseline from the workbook. Leaves bank data, phone links
    and control state alone."""
    rows = build_rows(path, PiiKeys.from_settings(get_settings()))
    conn = await _admin(admin_dsn)
    try:
        async with conn.transaction():
            return await write_baseline(conn, rows)
    finally:
        await conn.close()


async def load(path: Path | None = None, admin_dsn: str | None = None) -> LoadReport:
    rows = build_rows(path, PiiKeys.from_settings(get_settings()))
    conn = await _admin(admin_dsn)
    try:
        async with conn.transaction():
            await conn.execute(RESET_SQL)
            for table in LOAD_ORDER:
                await conn.copy_records_to_table(
                    table, schema_name="bank", records=rows[table], columns=COLUMNS[table]
                )
            await write_baseline(conn, rows)
        counts = {t: await conn.fetchval(f"SELECT count(*) FROM bank.{t}") for t in LOAD_ORDER}
    finally:
        await conn.close()
    return LoadReport(**counts)

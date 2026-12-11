"""Writes the generated bank to an Excel workbook shaped like the brief describes.

Sheets: About, Customer_Master (one row per customer, up to three account slots),
Last_5_Transactions, Card_Mapping, Data_Dictionary.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from aus_mockdata import spec
from aus_mockdata.bank import Customer, Dataset
from aus_shared.banking import ACCOUNT_TO_DEBIT_CARD

# (column, meaning, added by us beyond the brief's field list)
CUSTOMER_COLUMNS: list[tuple[str, str, bool]] = [
    ("CIF_ID", "Customer identifier (CIF)", False),
    ("Customer_Name", "Full name", False),
    ("Mobile_Number", "Registered mobile number, 10 digits", False),
    ("Date_of_Birth", "Date of birth, used as a verification factor", True),
]
for _slot in (1, 2, 3):
    CUSTOMER_COLUMNS += [
        (f"Account_{_slot}_Number", f"Savings account {_slot}: account number", False),
        (f"Account_{_slot}_Type", f"Savings account {_slot}: type (BSBDA ... Royale)", False),
        (f"Account_{_slot}_Balance", f"Savings account {_slot}: balance in rupees", False),
    ]  # fmt: skip
CUSTOMER_COLUMNS += [
    ("FD_Account_Number", "Fixed deposit account number", True),
    ("FD_Balance", "Fixed deposit principal in rupees", False),
    ("FD_Interest_Rate", "Fixed deposit interest rate, % per year", False),
    ("FD_Start_Date", "Date the deposit was booked; lets the maturity amount be computed", True),
    ("FD_Maturity_Date", "Fixed deposit maturity date", False),
    ("Loan_Account_Number", "Loan account number", True),
    ("Loan_Type", "Home, car, two-wheeler, personal, gold or business loan", True),
    ("Loan_Balance", "Loan principal outstanding in rupees", False),
    ("EMI_Amount", "Monthly instalment in rupees", False),
    ("EMIs_Paid", "Number of instalments paid", False),
    ("EMIs_Left", "Number of instalments remaining", False),
    ("EMI_Due_Date", "Next instalment due date", False),
    ("Debit_Card_Last4", "Last 4 digits of the debit card (linked to account 1)", False),
    ("ECOM_Status", "Debit card online (e-commerce) use: ON or OFF", False),
    ("POS_Status", "Debit card shop (POS) use: ON or OFF", False),
    ("ATM_Status", "Debit card ATM use: ON or OFF", False),
    ("Credit_Card_Last4", "Last 4 digits of the credit card", False),
    ("Credit_Card_Type", "LIT, Altura, Altura Plus, Vetta, Zenith, Zenith+ or ixigo AU", False),
    (
        "Credit_Card_Account_Number",
        "Card account number used in transaction history; not the card number",
        True,
    ),
    ("CC_Outstanding", "Credit card outstanding in rupees", False),
    ("CC_Limit", "Credit limit in rupees", False),
    ("CC_Due_Date", "Payment due date for the last statement", False),
    ("CC_Bill_Date", "Date of the last statement", False),
]

TRANSACTION_COLUMNS = [
    ("Account_Number", "Savings, fixed deposit, loan or credit card account number"),
    ("Transaction_Date", "Date of the transaction"),
    ("Description", "Narration as it would appear on a statement"),
    ("CR_DR", "CR for credit, DR for debit"),
    ("Amount", "Amount in rupees"),
]

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="5B2A86")


def _onoff(flag: bool) -> str:
    return "ON" if flag else "OFF"


def customer_row(c: Customer) -> list:
    row: list = [c.cif_id, c.name, c.mobile, c.dob]
    for slot in range(3):
        if slot < len(c.accounts):
            a = c.accounts[slot]
            row += [a.number, a.type.value, a.balance]
        else:
            row += [None, None, None]
    fd, loan, cc, dc = c.fixed_deposit, c.loan, c.credit_card, c.debit_card
    row += (
        [fd.number, fd.principal, fd.rate_pct, fd.start_date, fd.maturity_date]
        if fd
        else [None] * 5
    )
    row += (
        [loan.number, loan.loan_type, loan.outstanding, loan.emi, loan.emis_paid,
         loan.emis_left, loan.next_due_date]
        if loan
        else [None] * 7
    )  # fmt: skip
    row += [dc.last4, _onoff(dc.ecom_on), _onoff(dc.pos_on), _onoff(dc.atm_on)]
    row += (
        [cc.last4, cc.card_type, cc.account_number, cc.outstanding, cc.credit_limit,
         cc.due_date, cc.bill_date]
        if cc
        else [None] * 7
    )  # fmt: skip
    return row


def _cell(value):
    return float(value) if isinstance(value, Decimal) else value


def _header(ws, names: list[str]) -> None:
    ws.append(names)
    for i, _ in enumerate(names, start=1):
        cell = ws.cell(row=1, column=i)
        cell.font, cell.fill = HEADER_FONT, HEADER_FILL
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(28, len(names[i - 1]) + 4))
    ws.freeze_panes = "A2"


def write_workbook(ds: Dataset, path: Path | None = None) -> Path:
    path = path or spec.DATA_RAW / spec.WORKBOOK_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    about = wb.active
    about.title = "About"
    about.append(["Mock AU Core Banking (SIMULATED)"])
    about["A1"].font = Font(bold=True, size=14)
    about.append([spec.SIMULATED_NOTICE])
    about["A2"].alignment = Alignment(wrap_text=True)
    about.column_dimensions["A"].width = 110
    for line in (
        f"Snapshot date: {spec.AS_OF.isoformat()}",
        f"Customers: {len(ds.customers)}    Transactions: {len(ds.transactions)}",
        "Generated by tools/mockdata with a fixed seed; re-running gives identical data.",
        "Columns marked 'added' in Data_Dictionary go beyond the brief's field list.",
        "CIF0000001 to CIF0000003 hold every product and are used in demos.",
    ):
        about.append([line])

    ws = wb.create_sheet("Customer_Master")
    _header(ws, [name for name, _, _ in CUSTOMER_COLUMNS])
    for c in ds.customers:
        ws.append([_cell(v) for v in customer_row(c)])

    ws = wb.create_sheet("Last_5_Transactions")
    _header(ws, [name for name, _ in TRANSACTION_COLUMNS])
    for t in ds.transactions:
        ws.append([t.account_number, t.txn_date, t.description, t.cr_dr, float(t.amount)])

    ws = wb.create_sheet("Card_Mapping")
    _header(ws, ["Account_Type", "Debit_Card_Type"])
    for account_type, card_type in ACCOUNT_TO_DEBIT_CARD.items():
        ws.append([account_type.value, card_type.value])

    ws = wb.create_sheet("Data_Dictionary")
    _header(ws, ["Sheet", "Column", "Meaning", "Added_Beyond_Brief"])
    for name, meaning, added in CUSTOMER_COLUMNS:
        ws.append(["Customer_Master", name, meaning, "added" if added else ""])
    for name, meaning in TRANSACTION_COLUMNS:
        ws.append(["Last_5_Transactions", name, meaning, ""])

    for sheet in wb.worksheets[1:]:
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                if isinstance(cell.value, date):
                    cell.number_format = "yyyy-mm-dd"

    wb.properties.title = "Mock AU Core Banking (SIMULATED)"
    wb.properties.creator = "AU Saathi mock data generator"
    wb.save(path)
    return path

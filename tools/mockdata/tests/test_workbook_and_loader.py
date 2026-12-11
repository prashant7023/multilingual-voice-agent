import pytest
from cryptography.fernet import Fernet
from openpyxl import load_workbook

from aus_bank.security.pii import PiiKeys
from aus_mockdata import spec
from aus_mockdata.bank import generate
from aus_mockdata.loader import COLUMNS, LOAD_ORDER, build_rows
from aus_mockdata.reader import read_workbook
from aus_mockdata.workbook import write_workbook


@pytest.fixture(scope="module")
def workbook(tmp_path_factory):
    path = tmp_path_factory.mktemp("wb") / "bank.xlsx"
    write_workbook(generate(), path)
    return path


def test_workbook_has_the_briefs_sheets_and_a_simulated_notice(workbook):
    wb = load_workbook(workbook, read_only=True)
    assert tuple(wb.sheetnames) == spec.SHEETS
    assert "SIMULATED" in wb["About"]["A2"].value


def test_workbook_round_trips(workbook):
    data = read_workbook(workbook)
    assert len(data.customers) == spec.CUSTOMERS
    assert len(data.transactions) == spec.TRANSACTIONS
    first = data.customers[0]
    assert first["CIF_ID"] == "CIF0000001"
    assert len(str(first["Mobile_Number"])) == 10  # stays text, no lost leading digits
    assert len(str(first["Debit_Card_Last4"])) == 4


def test_loader_rows_encrypt_pii_and_map_card_types(workbook):
    keys = PiiKeys(hash_key=b"k", fernet_key=Fernet.generate_key())
    rows = build_rows(workbook, keys)
    for table in LOAD_ORDER:
        assert all(len(r) == len(COLUMNS[table]) for r in rows[table]), table
    customer = rows["customers"][0]
    mobile = str(read_workbook(workbook).customers[0]["Mobile_Number"])
    assert mobile.encode() not in customer[4]  # mobile_enc
    assert keys.decrypt(customer[4]) == mobile
    card_types = {r[4] for r in rows["debit_cards"]}
    assert card_types <= {
        "RuPay Classic", "RuPay Platinum", "Visa Gold", "Platinum Debit Card", "Royale Debit Card"
    }  # fmt: skip
    assert {r[6] for r in rows["transactions"]} == {
        "savings", "fixed_deposit", "loan", "credit_card"
    }  # fmt: skip

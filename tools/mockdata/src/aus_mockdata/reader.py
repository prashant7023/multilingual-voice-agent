"""Reads the workbook back into plain records. The loader works from the file, not from memory,
so the same path would take a real data file later."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook

from aus_mockdata import spec


@dataclass
class WorkbookData:
    customers: list[dict]
    transactions: list[dict]
    card_mapping: dict[str, str]


def _norm(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, float):
        return Decimal(str(v))
    return v


def _rows(ws) -> list[dict]:
    rows = ws.iter_rows(values_only=True)
    header = [str(h) for h in next(rows)]
    return [dict(zip(header, (_norm(v) for v in r), strict=True)) for r in rows if any(r)]


def read_workbook(path: Path | None = None) -> WorkbookData:
    path = path or spec.DATA_RAW / spec.WORKBOOK_NAME
    wb = load_workbook(path, read_only=True, data_only=True)
    mapping = {r["Account_Type"]: r["Debit_Card_Type"] for r in _rows(wb["Card_Mapping"])}
    data = WorkbookData(
        customers=_rows(wb["Customer_Master"]),
        transactions=_rows(wb["Last_5_Transactions"]),
        card_mapping=mapping,
    )
    wb.close()
    return data


def as_date(v) -> date | None:
    return v if isinstance(v, date) or v is None else date.fromisoformat(str(v))

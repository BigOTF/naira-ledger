import csv
from dataclasses import dataclass
from datetime import datetime
from io import StringIO
from typing import Literal

from app.normalise import parse_amount, parse_balance, parse_date


@dataclass(frozen=True)
class Transaction:
    source_line: int
    date: datetime
    description: str
    amount_kobo: int
    direction: Literal["debit", "credit"]
    balance_kobo: int | None


_ALIASES = {
    "transaction date": "date",
    "posting date": "date",
    "narration": "description",
    "details": "description",
    "withdrawal": "debit",
    "deposit": "credit",
    "running balance": "balance",
}
_FIELDS = {"date", "description", "amount", "debit", "credit", "balance"}


def _header(row: list[str]) -> dict[str, int] | None:
    names = [" ".join(cell.lower().split()) for cell in row]
    names = [_ALIASES.get(name, name) for name in names]
    columns = {name: i for i, name in enumerate(names) if name in _FIELDS}
    if not {"date", "description"} <= columns.keys():
        return None
    if any(names.count(key) > 1 for key in columns):
        raise ValueError("Duplicate column")
    if columns.keys() & {"debit", "credit", "amount"} not in (
        {"debit", "credit"},
        {"amount"},
    ):
        raise ValueError("Expected Amount or Debit and Credit")
    return columns


def _transaction(line: int, fields: dict[str, str]) -> Transaction:
    if not fields["description"].strip():
        raise ValueError("Missing description")
    amount = parse_amount(
        amount=fields.get("amount"),
        debit=fields.get("debit"),
        credit=fields.get("credit"),
    )
    balance = parse_balance(fields.get("balance"))
    if amount.amount_kobo >= 2**63 or (
        balance is not None and not -(2**63) <= balance < 2**63
    ):
        raise ValueError("Amount outside SQLite integer range")
    return Transaction(
        line,
        parse_date(fields["date"]),
        fields["description"],
        amount.amount_kobo,
        amount.direction,
        balance,
    )


def parse_csv(data: bytes) -> list[Transaction]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Expected UTF-8 CSV") from None
    if "\x00" in text:
        raise ValueError("Unexpected binary data")
    reader = csv.reader(StringIO(text, newline=""), strict=True)
    columns = None
    result = []
    line = 1
    try:
        while True:
            line = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if not any(cell.strip() for cell in row):
                continue
            if columns is None:
                columns = _header(row)
                width = len(row)
                continue
            if len(row) != width:
                raise ValueError("Wrong column count")
            result.append(_transaction(line, {k: row[i] for k, i in columns.items()}))
    except csv.Error:
        raise ValueError(f"Line {line}: malformed CSV") from None
    except ValueError as error:
        raise ValueError(f"Line {line}: {error}") from None
    if columns is None:
        raise ValueError("No statement header")
    if not result:
        raise ValueError("No transactions")
    return result

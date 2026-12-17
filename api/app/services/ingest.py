import csv
import re
from io import StringIO

from app.models.transactions import Transaction
from app.utils.normalise import parse_amount, parse_balance, parse_date

_ALIASES = {
    "transaction date": "date",
    "posting date": "date",
    "trans date": "date",
    "tran date": "date",
    "txn date": "date",
    "post date": "date",
    "date posted": "date",
    "transaction description": "description",
    "transaction details": "description",
    "transaction narration": "description",
    "particulars": "description",
    "remarks": "description",
    "remark": "description",
    "narration": "description",
    "details": "description",
    "debit amount": "debit",
    "credit amount": "credit",
    "debits": "debit",
    "credits": "credit",
    "withdrawals": "debit",
    "deposits": "credit",
    "dr": "debit",
    "cr": "credit",
    "money in": "credit",
    "money out": "debit",
    "withdrawal": "debit",
    "deposit": "credit",
    "running balance": "balance",
    "ledger balance": "balance",
    "transaction amount": "amount",
}
_FIELDS = {"date", "description", "amount", "debit", "credit", "balance"}


def _column(cell: str) -> str:
    name = " ".join(cell.lower().replace(".", " ").split())
    name = re.sub(r"\s*[(\[]?\s*(?:ngn|₦|naira)\s*[)\]]?$", "", name).strip()
    return _ALIASES.get(name, name)


def map_header(row: list[str]) -> dict[str, int] | None:
    names = [_column(cell) for cell in row]
    # Settlement can occur later than the transaction. Use it only as a fallback.
    if "date" not in names:
        names = ["date" if name == "value date" else name for name in names]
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


def build_transaction(line: int, fields: dict[str, str]) -> Transaction:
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
                columns = map_header(row)
                width = len(row)
                continue
            if len(row) != width:
                raise ValueError("Wrong column count")
            result.append(
                build_transaction(line, {k: row[i] for k, i in columns.items()})
            )
    except csv.Error:
        raise ValueError(f"Line {line}: malformed CSV") from None
    except ValueError as error:
        raise ValueError(f"Line {line}: {error}") from None
    if columns is None:
        raise ValueError("No statement header")
    if not result:
        raise ValueError("No transactions")
    return result

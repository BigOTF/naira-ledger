"""Render query results locally without asking a provider to interpret bank records."""

import re
from datetime import datetime, time


def _money(value: int) -> str:
    naira, kobo = divmod(abs(value), 100)
    return f"{'-' if value < 0 else ''}₦{naira:,}.{kobo:02}"


def _date(value: object) -> str:
    try:
        stamp = datetime.fromisoformat(str(value))
    except ValueError:
        return str(value)
    return stamp.strftime(
        "%d %b %Y" if stamp.time() == time.min else "%d %b %Y at %H:%M"
    ).lstrip("0")


def _description(value: object) -> str:
    text = " ".join(str(value).split())
    return re.sub(r"\d{7,}", "••••", text)


def _transaction(row: dict) -> str:
    debit = row.get("direction") == "debit"
    amount = _money(row["amount_kobo"])
    description = _description(row.get("description") or "")
    recipient = (
        re.search(r"\bOUTWARD\s+TO\s+(.+?)\s+-\s+(.+)", description, re.IGNORECASE)
        if debit
        else None
    )
    title = (
        f"You sent {amount}"
        if recipient
        else f"{'Debit' if debit else 'Credit'} of {amount}"
    )
    lines = [title]
    if recipient:
        lines.extend([f"Recipient: {recipient[2].title()}", f"Bank: {recipient[1]}"])
    elif description:
        lines.append(f"Description: {description}")
    if row.get("date"):
        lines.append(f"Date: {_date(row['date'])}")
    if row.get("category") and row["category"] != "unknown":
        lines.append(f"Category: {row['category'].replace('_', ' ').title()}")
    if isinstance(row.get("balance_kobo"), int):
        lines.append(f"Balance after: {_money(row['balance_kobo'])}")
    return "\n".join(lines)


def _record(row: dict) -> str:
    if isinstance(row.get("amount_kobo"), int) and row.get("direction") in (
        "debit",
        "credit",
    ):
        return _transaction(row)
    lines = []
    for key, value in row.items():
        name = key.lower()
        if name in ("id", "source_line") and len(row) > 1:
            continue
        label = name.replace("_kobo", "").replace("_", " ").capitalize()
        if isinstance(value, int) and "kobo" in name:
            value = _money(value)
        elif name == "date":
            value = _date(value)
        elif name == "description":
            value = _description(value)
        lines.append(f"{label}: {value if value is not None else '—'}")
    return "\n".join(lines) or "Transaction found."


def format_answer(rows: list[dict]) -> str:
    if not rows or all(v is None for row in rows for v in row.values()):
        return "No matching transactions."
    records = [_record(row) for row in rows[:10]]
    if len(rows) > 10:
        records.append(
            f"Showing 10 of {len(rows)} results. Narrow your question to see fewer matches."
        )
    return "\n\n".join(records)

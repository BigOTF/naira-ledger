import re
from datetime import datetime
from typing import Literal, NamedTuple

_MONTHS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
]
_DATE = re.compile(
    r"(?P<day>[0-9]{2})(?:/(?P<number>[0-9]{2})/|-(?P<name>[a-zA-Z]{3})-)"
    r"(?P<year>[0-9]{4})(?: +(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2})"
    r"(?::(?P<second>[0-9]{2}))?)?"
)
_MONEY = re.compile(
    r"(?P<before>[+-]?)\s*(?:(?:₦|NGN)\s*(?P<after>[+-]?)\s*)?"
    r"(?P<whole>[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.(?P<fraction>[0-9]{1,2}))?",
    re.IGNORECASE,
)


class Amount(NamedTuple):
    amount_kobo: int
    direction: Literal["debit", "credit"]


def parse_date(value: str) -> datetime:
    """Preserve the bank's local wall time without assuming a timezone."""
    match = _DATE.fullmatch(value.strip())
    if not match:
        raise ValueError("Invalid statement date format")
    if match["name"]:
        month = _MONTHS.index(match["name"].lower()) + 1
    else:
        month = int(match["number"])
    return datetime(
        int(match["year"]),
        month,
        int(match["day"]),
        int(match["hour"] or 0),
        int(match["minute"] or 0),
        int(match["second"] or 0),
    )


def parse_kobo(value: str) -> int:
    match = _MONEY.fullmatch(value.strip())
    if not match or (match["before"] and match["after"]):
        raise ValueError("Invalid NGN amount")
    whole = int(match["whole"].replace(",", ""))
    fraction = (match["fraction"] or "").ljust(2, "0")
    kobo = whole * 100 + int(fraction)
    return -kobo if (match["before"] or match["after"]) == "-" else kobo


def parse_balance(value: str | None) -> int | None:
    return parse_kobo(value) if value and value.strip() else None


def parse_amount(
    *,
    amount: str | None = None,
    debit: str | None = None,
    credit: str | None = None,
) -> Amount:
    """Return a positive magnitude and a separate direction."""
    signed = parse_balance(amount)
    outgoing = parse_balance(debit)
    incoming = parse_balance(credit)
    if signed is not None:
        if outgoing is not None or incoming is not None:
            raise ValueError("Cannot combine signed and split amounts")
    else:
        outgoing = outgoing or 0
        incoming = incoming or 0
        if outgoing < 0 or incoming < 0 or (outgoing and incoming):
            raise ValueError("Expected only one positive debit or credit")
        signed = incoming - outgoing
    if not signed:
        raise ValueError("Missing or zero transaction amount")
    return Amount(abs(signed), "debit" if signed < 0 else "credit")

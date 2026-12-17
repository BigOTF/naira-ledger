import csv
import re
from pathlib import Path

import pytest

HEADERS = {
    "split": ["Transaction Date", "Narration", "Debit", "Credit", "Balance"],
    "signed": ["Date", "Description", "Amount", "Balance"],
    "preamble": ["Posting Date", "Details", "Withdrawal", "Deposit", "Running Balance"],
}

# Hand-calculated transaction count, total debits and total credits in kobo.
EXPECTED = {
    "split": (6, 650_075, 10_100_000),
    "signed": (6, 1_101_075, 5_200_000),
    "preamble": (6, 147_500, 2_500_000),
}


def _kobo(value: str) -> int:
    assert re.fullmatch(r"[+-]?₦?\d{1,3}(?:,\d{3})*\.\d{2}", value)
    return int(value.translate(str.maketrans("", "", "₦,.")))


@pytest.mark.parametrize("name", EXPECTED)
def test_statement_fixture(name: str) -> None:
    path = Path(__file__).parent / "fixtures" / f"{name}.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream, strict=True))

    if name == "preamble":
        assert rows[:3] == [["DEMO BANK ACCOUNT STATEMENT"], ["Currency", "NGN"], []]
        rows = rows[3:]

    header, *transactions = rows
    assert header == HEADERS[name]
    debits = credits = 0
    for row in transactions:
        assert len(row) == len(header)
        date, narration, *amounts, balance = row
        assert date.strip() and narration.strip()
        if name == "signed":
            change = _kobo(amounts[0])
        else:
            debit, credit = amounts
            assert bool(debit) != bool(credit)
            magnitude = _kobo(debit or credit)
            assert magnitude > 0
            change = -magnitude if debit else magnitude

        debits += max(-change, 0)
        credits += max(change, 0)
        assert _kobo(balance) == credits - debits

    assert (len(transactions), debits, credits) == EXPECTED[name]

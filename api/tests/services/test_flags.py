from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from app.db.storage import StatementStore
from app.models.transactions import StoredTransaction
from app.services.flags import find_flags
from app.services.ingest import parse_csv


def _row(i, amount):
    return StoredTransaction(
        i + 1, datetime(2025, 10, i), "Cafe", amount, "debit", None, i, "food"
    )


def test_repeated_ride(tmp_path):
    store = StatementStore(tmp_path)
    rows = parse_csv(
        (Path(__file__).parents[1] / "fixtures" / "signed.csv").read_bytes()
    )
    (flag,) = find_flags(store.read(store.save(rows)))
    assert (flag.transaction_id, flag.kind) == (3, "possible_duplicate")
    assert "transaction 2" in flag.reason


def test_duplicate_key():
    a = _row(1, 500)
    rows = [
        a,
        replace(a, id=2, description=" CAFE "),
        replace(a, id=3, direction="credit"),
        replace(a, id=4, amount_kobo=501),
        replace(a, id=5, description="Restaurant"),
        _row(6, 500),
    ]
    assert [f.transaction_id for f in find_flags(rows)] == [2]


def test_transfer_timing_and_recipient():
    rows = [
        replace(
            _row(i, 10_000_000),
            category="transfer",
            description="NIP TO DEMO",
            date=datetime(2026, 1, 1, 4, minute),
        )
        for i, minute in enumerate([0, 6, 10, 21], 1)
    ]
    flags = find_flags(rows[::-1])
    assert [f.transaction_id for f in flags if f.kind == "new_recipient"] == [1]
    assert [f.transaction_id for f in flags if f.kind == "rapid_transfers"] == [3]
    assert sum(f.kind == "overnight_transfer" for f in flags) == 4
    assert not find_flags(
        [replace(rows[0], date=datetime(2026, 1, 1), amount_kobo=9_999_999)]
    )


def test_fee_threshold():
    rows = [
        replace(_row(i, amount), category="fees")
        for i, amount in enumerate([50000, 50001], 1)
    ]
    rows.append(replace(rows[1], id=3, direction="credit"))
    (flag,) = find_flags(rows)
    assert (flag.transaction_id, flag.kind) == (2, "unusual_fee")


@pytest.mark.parametrize(
    ("amounts", "ids"),
    [
        ([1, 1, 1, 1000], []),
        ([100, 100, 100, 100, 300], []),
        ([100, 100, 100, 100, 301], [5]),
        ([99, 100, 100, 101, 110, 301], []),
        ([99, 100, 100, 101, 110, 302], [6]),
    ],
)
def test_outliers(amounts, ids):
    rows = [_row(i, n) for i, n in enumerate(amounts, 1)]
    rows.extend(
        [
            replace(_row(7, 5000), direction="credit"),
            replace(_row(8, 5000), category="transport"),
        ]
    )
    assert [(f.transaction_id, f.kind) for f in find_flags(rows)] == [
        (i, "spending_outlier") for i in ids
    ]

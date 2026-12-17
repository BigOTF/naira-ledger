from pathlib import Path

import pytest

from app.services.ingest import parse_csv


@pytest.mark.parametrize(
    ("name", "first", "changes"),
    [
        ("split", 2, [10000000, -250000, -345075, -50000, -5000, 100000]),
        ("signed", 2, [5000000, -150000, -150000, -1075, 200000, -800000]),
        ("preamble", 5, [2000000, -20000, -2500, -100000, 500000, -25000]),
    ],
)
def test_fixtures(name, first, changes):
    rows = parse_csv(
        (Path(__file__).parents[1] / "fixtures" / f"{name}.csv").read_bytes()
    )
    balance = 0
    for line, (row, change) in enumerate(zip(rows, changes, strict=True), first):
        balance += change
        assert row.source_line == line
        assert row.amount_kobo == abs(change)
        assert row.direction == ("credit" if change > 0 else "debit")
        assert row.balance_kobo == balance


def test_multiline():
    rows = parse_csv(
        '\ufeff AMOUNT ,Date,Details\n1,01/10/2025," A,\nB "\n\n-2,02/10/2025,C'.encode()
    )
    assert rows[0].description == " A,\nB "
    assert rows[0].balance_kobo is None
    assert rows[1].source_line == 5
    assert rows[1].date.isoformat() == "2025-10-02T00:00:00"


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff",
        b"junk",
        b"Date,Details,Amount",
        b"Date,Details,Debit",
        b"Date,Details,Amount,Credit",
        b"Date,Details,Amount,Amount",
    ],
)
def test_bad_file(data):
    with pytest.raises(ValueError):
        parse_csv(data)


@pytest.mark.parametrize(
    "bad",
    [
        '"oops',
        "01/10/2025,A",
        "01/10/2025,,2",
        "bad,A,2",
        "01/10/2025,A,1.001",
        "01/10/2025,A,999999999999999999",
    ],
)
def test_line_error(bad):
    with pytest.raises(ValueError, match="Line 3"):
        parse_csv(("Date,Details,Amount\n01/10/2025,A,1\n" + bad).encode())

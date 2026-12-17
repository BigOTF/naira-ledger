from datetime import datetime

import pytest

from app.models.transactions import Amount
from app.utils.normalise import parse_amount, parse_balance, parse_date, parse_kobo


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" 01/10/2025 ", datetime(2025, 10, 1)),
        ("29/02/2024 23:59", datetime(2024, 2, 29, 23, 59)),
        ("01-Oct-2025", datetime(2025, 10, 1)),
        ("02-OCT-2025 07:30:09", datetime(2025, 10, 2, 7, 30, 9)),
    ],
)
def test_parse_date(raw, expected):
    assert parse_date(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "29/02/2025",
        "01-Abc-2025",
        "2025-10-01",
        "01/10/2025 24:00",
        "01/10/2025 12:60",
    ],
)
def test_invalid_date(raw):
    with pytest.raises(ValueError):
        parse_date(raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("₦100,000.00", 10_000_000),
        (" -₦ 3,450.75 ", -345_075),
        ("ngn +0.01", 1),
        ("₦-0.5", -50),
        ("+2500", 250_000),
        (".75", 75),
        ("-.5", -50),
        ("₦.01", 1),
        ("90,071,992,547,409.93", 9_007_199_254_740_993),
    ],
)
def test_exact_kobo(raw, expected):
    result = parse_kobo(raw)
    assert type(result) is int
    assert result == expected


@pytest.mark.parametrize(
    "raw",
    ["", " ", "1,00", "12,3456", "1.001", "1.000", "1.", "1e3", "-₦-2", "$5", "NaN"],
)
def test_invalid_money(raw):
    with pytest.raises(ValueError):
        parse_kobo(raw)


@pytest.mark.parametrize(
    ("raw", "expected"), [(None, None), (" ", None), ("0", 0), ("-10.75", -1075)]
)
def test_balance(raw, expected):
    assert parse_balance(raw) == expected


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"amount": "-1,500.00"}, Amount(150_000, "debit")),
        ({"amount": "+50,000.00"}, Amount(5_000_000, "credit")),
        ({"amount": "2.25"}, Amount(225, "credit")),
        ({"debit": "₦2,500.00", "credit": ""}, Amount(250_000, "debit")),
        ({"debit": "0.00", "credit": "25"}, Amount(2500, "credit")),
        ({"debit": "10", "credit": "0"}, Amount(1000, "debit")),
    ],
)
def test_amount_direction(fields, expected):
    assert parse_amount(**fields) == expected


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"amount": " "},
        {"amount": "0"},
        {"debit": "0", "credit": "0"},
        {"debit": "1", "credit": "2"},
        {"debit": "-1"},
        {"credit": "-2"},
        {"amount": "1", "credit": "1"},
        {"amount": "-1", "debit": "0"},
        {"debit": "10", "credit": "bad"},
    ],
)
def test_invalid_amount(fields):
    with pytest.raises(ValueError):
        parse_amount(**fields)

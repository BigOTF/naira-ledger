import pytest

from app.services.categorise import categorise


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("nip / Salary", "salary"),
        ("TRF BUS-FARE", "transport"),
        ("WEB DEMO RIDE", "transport"),
        ("NIP refund DEMO MART", "refund"),
        ("NIP TRANSFER CHARGE", "fees"),
        ("SMS ALERT FEE", "fees"),
        ("ACCOUNT_MAINTENANCE", "fees"),
        ("STAMP DUTY", "fees"),
        ("USSD AIRTIME", "airtime_data"),
        ("USSD DATA BUNDLE", "airtime_data"),
        ("POS DEMO CAFE", "food"),
        ("POS PHARMACY", "health"),
        ("TRF FROM CLIENT", "transfer"),
        ("NIP/001", "transfer"),
        ("POS SMART COFFEE", "unknown"),
        ("WEB", "unknown"),
        ("", "unknown"),
    ],
)
def test_category(description, expected):
    assert categorise(description) == expected

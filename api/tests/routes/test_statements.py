from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.constants.limits import MAX_FILE_BYTES
from app.db.storage import StatementStore
from app.main import app
from app.routes.dependencies import get_root, get_store


@pytest.fixture
def client(tmp_path):
    app.dependency_overrides[get_store] = lambda: StatementStore(tmp_path)
    try:
        with TestClient(app) as session:
            yield session
    finally:
        del app.dependency_overrides[get_store]


def test_reports(client):
    from io import BytesIO
    from zipfile import ZipFile

    from pypdf import PdfReader

    params = _upload(client, "signed")
    result = client.get("/report", params=dict(params, kind="pdf"))
    assert result.headers["cache-control"] == "no-store"
    text = PdfReader(BytesIO(result.content)).pages[0].extract_text()
    assert "2025-10" in text and "Transport    3,000.00" in text and "#3" in text
    data = b"Date,Description,Amount\n01/10/2025,=1+1,-90071992547409.93"
    receipt = client.post("/upload", files={"file": ("test.csv", data)}).json()
    result = client.get("/report", params=dict(receipt, kind="xlsx"))
    with ZipFile(BytesIO(result.content)) as book:
        assert b"<f>" not in book.read("xl/worksheets/sheet1.xml")
        shared = book.read("xl/sharedStrings.xml")
        assert b"=1+1" in shared and b"9007199254740993" in shared
        assert b"Flags" in book.read("xl/workbook.xml")


def test_delete_and_expire(client, tmp_path):
    first, second = _upload(client, "signed"), _upload(client, "signed")
    change = dict(first, action="delete")
    assert client.post("/privacy", json=change).status_code == 200
    assert client.post("/privacy", json=change).status_code == 404
    assert client.get("/transactions", params=first).status_code == 404
    assert client.post(
        "/privacy", json=dict(second, action="schedule", days=1)
    ).is_success
    assert client.get("/transactions", params=second).is_success
    next(tmp_path.glob("*.expires")).write_text("0")
    assert client.get("/transactions", params=second).status_code == 404


def test_correct_category(client):
    from app.services.categorise import categorise

    assert categorise("OUTWARD TO OPAY - DEMO") == "transfer"
    assert categorise("NIP CHOWDECK") == "food"
    first, second = _upload(client, "signed"), _upload(client, "signed")
    change = dict(first, transaction_id=1, category="rent")
    assert client.post("/category", json=change).status_code == 200
    assert (
        client.post("/category", json=dict(change, category="oops")).status_code == 422
    )
    for params, expected in [(first, "rent"), (second, "transfer")]:
        assert (
            client.get("/transactions", params=params).json()["items"][0]["category"]
            == expected
        )


def _upload(client, name):
    data = (Path(__file__).parents[1] / "fixtures" / f"{name}.csv").read_bytes()
    response = client.post(
        "/upload", files={"file": ("statement.csv", data, "text/csv")}
    )
    assert response.status_code == 201
    assert response.json()["transaction_count"] == 6
    return {"statement_id": response.json()["statement_id"]}


@pytest.mark.parametrize(
    ("name", "amount", "category"),
    [
        ("signed", 5000000, "transfer"),
        ("split", 10000000, "salary"),
        ("preamble", 2000000, "salary"),
    ],
)
def test_upload(client, name, amount, category):
    params = _upload(client, name)
    page = client.get("/transactions", params=params).json()
    assert page["total"] == len(page["items"]) == 6
    first = page["items"][0]
    assert (first["amount_kobo"], first["category"]) == (amount, category)
    flags = client.get("/flags", params=params).json()
    assert [f["transaction_id"] for f in flags] == ([3] if name == "signed" else [])


def test_pages(client):
    a = _upload(client, "signed")
    b = _upload(client, "split")
    for params, description in [(a, "WEB DEMO RIDE"), (b, "TRF BUS FARE")]:
        page = client.get(
            "/transactions", params=params | {"offset": 1, "limit": 1}
        ).json()
        (item,) = page["items"]
        assert page["total"] == 6 and item["description"] == description
    for invalid in [{"limit": 0}, {"limit": 201}, {"offset": -1}]:
        assert client.get("/transactions", params=a | invalid).status_code == 422


@pytest.mark.parametrize("endpoint", ["/flags", "/transactions"])
def test_missing(client, endpoint):
    assert (
        client.get(endpoint, params={"statement_id": str(uuid4())}).status_code == 404
    )
    assert client.get(endpoint, params={"statement_id": "bad"}).status_code == 422


def test_invalid_uploads(client, tmp_path):
    for data, code in [
        (b"", 422),
        (b"junk", 422),
        (b"Date,Details,Amount\nbad,ABC,1", 422),
        (b"x" * (MAX_FILE_BYTES + 1), 413),
    ]:
        assert (
            client.post("/upload", files={"file": ("a.csv", data)}).status_code == code
        )
    assert not list(tmp_path.iterdir())


def test_default_storage_location():
    assert get_root() == Path(__file__).resolve().parents[2] / "statements"


def test_api_contract():
    paths = app.openapi()["paths"]
    for path, method in [
        ("/health", "get"),
        ("/upload", "post"),
        ("/transactions", "get"),
        ("/flags", "get"),
    ]:
        assert method in paths[path]


def test_locked_statement(client, tmp_path):
    data = (Path(__file__).parents[1] / "fixtures" / "locked.pdf").read_bytes()
    files = {"file": ("bank.PDF", data, "application/pdf")}
    for secret in ("", "incorrect-secret"):
        response = client.post("/upload", files=files, data={"password": secret})
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "pdf_password"
        assert "incorrect-secret" not in response.text
        assert not list(tmp_path.iterdir())
    response = client.post("/upload", files=files, data={"password": "demo-only"})
    assert response.status_code == 201
    assert response.json()["transaction_count"] == 3
    (db,) = tmp_path.iterdir()
    assert b"demo-only" not in db.read_bytes()
    assert "demo-only" not in response.text


def test_invalid_pdf(client, tmp_path):
    for name, data, status in [
        ("file.pdf", b"Date,Details,Amount", 422),
        ("bank.pdf", b"%PDF-broken", 422),
        ("bank.exe", b"bad", 415),
    ]:
        assert (
            client.post("/upload", files={"file": (name, data)}).status_code == status
        )
    assert not list(tmp_path.iterdir())

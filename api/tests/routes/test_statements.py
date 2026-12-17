from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.constants.limits import MAX_FILE_BYTES
from app.db.storage import StatementStore
from app.main import app
from app.routes.dependencies import get_store


@pytest.fixture
def client(tmp_path):
    app.dependency_overrides[get_store] = lambda: StatementStore(tmp_path)
    try:
        with TestClient(app) as session:
            yield session
    finally:
        del app.dependency_overrides[get_store]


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
    assert get_store().root == Path(__file__).resolve().parents[2] / "statements"


def test_api_contract():
    paths = app.openapi()["paths"]
    for path, method in [
        ("/health", "get"),
        ("/upload", "post"),
        ("/transactions", "get"),
        ("/flags", "get"),
    ]:
        assert method in paths[path]

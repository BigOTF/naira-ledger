from fastapi.testclient import TestClient

from app.main import app
from app.routes.dependencies import get_root


def test_recovery_and_origin(tmp_path, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_root, lambda: tmp_path)
    payload = {"username": "example", "password": "test-only-password"}
    with TestClient(app, headers={"Origin": "http://localhost:3000"}) as client:
        result = client.post("/account/register", json=payload)
        assert "samesite=strict" in result.headers["set-cookie"].lower()
        old = result.cookies["ledger"]
        assert (
            client.post(
                "/logout", headers={"Origin": "https://bad.invalid"}
            ).status_code
            == 403
        )
        assert client.get("/session").json()["username"] == "example"
        reset = dict(
            payload,
            password="new-password-for-demo",
            code=result.json()["recovery_code"],
        )
        assert (
            client.post("/account/reset", json=dict(reset, code="invalid")).status_code
            == 401
        )
        assert (
            client.post("/account/reset", json=reset).json()["recovery_code"]
            != reset["code"]
        )
        assert client.post("/account/reset", json=reset).status_code == 401
        assert (
            client.get("/history", headers={"Cookie": "ledger=" + old}).status_code
            == 401
        )
        assert client.post("/account/login", json=payload).status_code == 401
        assert client.post("/account/login", json=reset).is_success


def test_invalid_password_is_not_echoed(tmp_path, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_root, lambda: tmp_path)
    with TestClient(app) as client:
        result = client.post(
            "/account/register", json={"username": "example", "password": "redact-me"}
        )
        assert result.status_code == 422 and "redact-me" not in result.text


def test_sign_in_throttled(tmp_path, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_root, lambda: tmp_path)
    monkeypatch.setattr("app.db.accounts.time", lambda: 123456)
    with TestClient(app) as client:
        for _ in range(10):
            assert (
                client.post(
                    "/account/login",
                    json={"username": "demo", "password": "wrong-password"},
                ).status_code
                == 401
            )
        assert (
            client.post(
                "/account/login",
                json={"username": "demo", "password": "wrong-password"},
            ).status_code
            == 429
        )

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.routes.dependencies import get_root


def test_password_minimum(tmp_path, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_root, lambda: tmp_path)
    with TestClient(app, headers={"Origin": "http://localhost:3000"}) as client:
        data = {"username": "demo"}
        for action in ("register", "reset", "login"):
            path = "/account/" + action
            data["password"] = "123456789"
            assert client.post(path, json=data).status_code == 422
            data["password"] = "first-pass" if action == "register" else "next-pass1"
            response = client.post(path, json=data)
            assert response.status_code == 200
            if action == "register":
                data["code"] = response.json()["recovery_code"]
            elif action == "reset":
                assert response.json()["recovery_code"] != data.pop("code")


def test_guest_expiry_after_tab_closed(tmp_path, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_root, lambda: tmp_path)
    first = {"Authorization": "Bearer guest-" + "a" * 64}
    other = {"Authorization": "Bearer guest-" + "b" * 64}
    with TestClient(app, headers={"Origin": "http://localhost:3000"}) as client:
        data = (Path(__file__).parents[1] / "fixtures" / "signed.csv").read_bytes()
        receipt = client.post(
            "/upload", files={"file": ("test.csv", data)}, headers=first
        ).json()
        assert client.get("/history", headers=other).json() == []
        assert client.post(
            "/privacy",
            headers=first,
            json=dict(receipt, action="schedule", days=1),
        ).is_success
        marker = next(tmp_path.glob("guest-*/*.expires"))
        marker.write_text("0")
        assert client.get("/history", headers=other).is_success
        assert not marker.with_suffix(".db").exists()


def test_isolation_and_logout(tmp_path, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_root, lambda: tmp_path)
    with TestClient(app, headers={"Origin": "http://localhost:3000"}) as client:

        def login(name, action="register"):
            response = client.post(
                "/account/" + action,
                json={"username": name, "password": "synthetic-pass-42"},
            )
            assert "token" not in response.json()
            assert "httponly" in response.headers["set-cookie"].lower()
            cookie = response.cookies["ledger"]
            client.cookies.clear()
            return {"Cookie": "ledger=" + cookie}

        assert client.get("/history").status_code == 401
        alice = login("alice")
        bob = login("bob")
        data = (Path(__file__).parents[1] / "fixtures" / "signed.csv").read_bytes()
        receipt = client.post(
            "/upload", files={"file": ("test.csv", data)}, headers=alice
        ).json()
        params = {"statement_id": receipt["statement_id"]}
        assert client.get("/history", headers=bob).json() == []
        assert (
            client.get("/transactions", params=params, headers=bob).status_code == 404
        )
        assert client.get("/flags", params=params, headers=bob).status_code == 404
        assert (
            client.post(
                "/category",
                json=dict(params, transaction_id=1, category="food"),
                headers=bob,
            ).status_code
            == 404
        )
        assert (
            client.post(
                "/privacy", json=dict(params, action="delete"), headers=bob
            ).status_code
            == 404
        )
        assert (
            client.post(
                "/ask", json=dict(params, question="How much?"), headers=bob
            ).status_code
            == 404
        )
        assert client.post("/logout", headers=alice).is_success
        assert client.get("/history", headers=alice).status_code == 401
        assert (
            client.post(
                "/account/login",
                json={"username": "alice", "password": "incorrect-password"},
            ).status_code
            == 401
        )
        again = login("Alice", "login")
        assert (
            client.get("/history", headers=again).json()[0]["statement_id"]
            == params["statement_id"]
        )
        with patch("app.db.accounts.time", return_value=9999999999):
            assert client.get("/history", headers=again).status_code == 401

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.routes.dependencies import get_root


def test_mail_recovery(tmp_path, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_root, lambda: tmp_path)
    monkeypatch.setenv("RESEND_API_KEY", "test")
    monkeypatch.setenv("RECOVERY_FROM", "sender@example.org")
    user = {"username": "demo", "password": "example-pass"}
    with (
        TestClient(app, headers={"Origin": "http://localhost:3000"}) as client,
        patch("app.services.mail.send", return_value=True) as send,
    ):

        def post(action, **data):
            return client.post("/account/email/" + action, json=data)

        data = {"email": "demo@example.org", "password": user["password"]}
        assert post("start", **data).status_code == 401
        old = client.post("/account/register", json=user).json()["recovery_code"]
        assert post("start", **dict(data, password="incorrect")).status_code == 401
        assert post("start", **data).is_success
        code = send.call_args.args[1]
        assert post("confirm", code="invalid").status_code == 400
        assert post("confirm", code=code).is_success
        assert client.get("/account/email").json()["verified"]
        assert (
            client.post("/account/reset", json=dict(user, code=old)).status_code == 401
        )
        assert (
            post("forgot", username="unknown").json()
            == post("forgot", username="demo").json()
        )
        assert send.call_count == 2
        reset = dict(user, password="new-password", code=send.call_args.args[1])
        with patch("app.db.accounts.time", return_value=9999999999):
            assert client.post("/account/reset", json=reset).status_code == 401
        assert client.post("/account/reset", json=reset).json()["recovery_code"] is None
        assert client.post("/account/reset", json=reset).status_code == 401

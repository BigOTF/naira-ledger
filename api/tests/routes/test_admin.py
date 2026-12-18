from pathlib import Path
from time import perf_counter

from fastapi.testclient import TestClient

from app import llm
from app.db.engine import local
from app.main import app
from app.routes.dependencies import get_root
from app.services import metrics


def test_owner_dashboard(tmp_path, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_root, lambda: tmp_path)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    password = "synthetic-admin-pass"
    with TestClient(
        app, base_url="https://testserver", headers={"Origin": app.state.origin}
    ) as client:
        assert client.get("/admin").status_code == 404
        monkeypatch.setenv("ADMIN_PASSWORD", password)
        monkeypatch.setenv("DATABASE_URL", "testing")
        engine = local(tmp_path)
        monkeypatch.setattr(metrics, "postgres", lambda: engine)
        assert client.post(
            "/account/register",
            json={"username": "private-user", "password": "private-password"},
        ).is_success
        assert "Activity overview" not in client.get("/admin").text
        assert client.post("/admin", data={"password": "wrong"}).status_code == 401
        assert (
            client.post(
                "/admin",
                data={"password": password},
                headers={"Origin": "https://bad.invalid"},
            ).status_code
            == 403
        )
        csv = (Path(__file__).parents[1] / "fixtures" / "signed.csv").read_bytes()
        key = client.post("/upload", files={"file": ("secret.csv", csv)}).json()[
            "statement_id"
        ]
        assert client.post("/upload").status_code == 422

        def generate(prompt, *, provider, observe):
            observe(3912)
            return "SELECT COUNT(*) FROM transactions"

        monkeypatch.setenv("LLM_PROVIDER", "groq")
        monkeypatch.setattr(llm, "generate_sql", generate)
        assert client.post(
            "/ask", json={"statement_id": key, "question": "private question"}
        ).is_success
        metrics.count("google", "ok", perf_counter())
        result = client.post("/admin", data={"password": password})
        assert result.headers["cache-control"] == "no-store"
        assert "New accounts<strong>1" in result.text
        assert "Uploads<strong>1" in result.text
        assert "HTTP 422" in result.text
        assert "3,912" in result.text and "0/1" in result.text
        for private in (
            "private-user",
            "secret.csv",
            "private question",
            key,
            password,
        ):
            assert private not in result.text
        cookie = client.cookies["ledger_owner"]
        assert "Activity overview" not in client.post("/admin/logout").text
        assert (
            "Activity overview"
            not in client.get(
                "/admin", headers={"cookie": "ledger_owner=" + cookie}
            ).text
        )

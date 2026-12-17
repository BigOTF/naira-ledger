from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import llm
from app.db.storage import StatementStore
from app.main import app
from app.routes.dependencies import get_store


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides, get_store, lambda: StatementStore(tmp_path)
    )
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "")
    with TestClient(app) as session:
        yield session


def _request(client, year=2025):
    data = f"Date,Description,Amount\n01/10/2025,PRIVATE,-90071992547409.93\n02/10/{year},B,1"
    receipt = client.post("/upload", files={"file": ("x.csv", data)}).json()
    return {
        "statement_id": receipt["statement_id"],
        "question": "How much did I spend in October?",
    }


def test_repair(client, monkeypatch):
    prompts = []
    attempts = iter(
        [
            "DELETE FROM transactions",
            "SELECT missing FROM transactions",
            "SELECT SUM(amount_kobo) AS total_kobo FROM transactions WHERE direction='debit'",
        ]
    )

    def generate(prompt):
        prompts.append(prompt)
        return next(attempts)

    monkeypatch.setattr(llm, "generate_sql", generate)
    answer = client.post("/ask", json=_request(client)).json()
    assert answer["retries"] == 2 and "₦90,071,992,547,409.93" in answer["answer"]
    assert "Expected one SELECT" in prompts[1] and "no such column" in prompts[2]
    assert "PRIVATE" not in "".join(prompts)


def test_limit_and_empty(client, monkeypatch):
    payload = _request(client)
    prompts = []
    monkeypatch.setattr(
        llm,
        "generate_sql",
        lambda prompt: prompts.append(prompt) or "SELECT * FROM other",
    )
    result = client.post("/ask", json=payload).json()
    assert result["status"] == "failed" and result["retries"] == 3 and len(prompts) == 4
    monkeypatch.setattr(
        llm, "generate_sql", lambda _: "SELECT id FROM transactions WHERE id=99"
    )
    assert (
        client.post("/ask", json=payload).json()["answer"]
        == "No matching transactions."
    )


def test_clarify_and_unavailable(client):
    payload = _request(client, 2026)
    assert client.post("/ask", json=payload).json()["status"] == "clarify"
    payload["question"] += " 2025"
    assert client.post("/ask", json=payload).status_code == 503
    payload["statement_id"] = str(uuid4())
    assert client.post("/ask", json=payload).status_code == 404
    payload["question"] = " "
    assert client.post("/ask", json=payload).status_code == 422

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import llm
from app.db.storage import StatementStore
from app.main import app
from app.routes import questions
from app.routes.dependencies import get_store
from app.services.chat_memory import DailyBudget, session_for


def test_render_demo(client, monkeypatch):
    monkeypatch.setenv("LEDGER_DEMO", "1")
    monkeypatch.setattr(
        llm, "generate_sql", lambda *_: pytest.fail("Unexpected model call")
    )
    payload = _request(client)
    assert client.post("/ask", json=payload).status_code == 422
    for question in questions._PRESETS:
        result = client.post("/ask", json=dict(payload, question=question))
        assert result.json()["status"] == "answered"
    monkeypatch.setenv("GROQ_API_KEY", "dummy")
    monkeypatch.setattr(
        llm, "generate_sql", lambda _: "SELECT COUNT(*) FROM transactions"
    )
    assert client.post("/ask", json=payload).json()["status"] == "answered"


def test_render_key(monkeypatch):
    import base64

    from app.db.vault import cipher

    key = bytes(range(32))
    monkeypatch.setenv("STATEMENT_KEY", base64.b64encode(key).decode())
    data = cipher().encrypt(bytes(12), b"sample", None)
    monkeypatch.setenv("STATEMENT_KEY", key.hex())
    assert cipher().decrypt(bytes(12), data, None) == b"sample"


def test_grouped_chart():
    from app.services.questions import _chart, _weekly

    rows = [
        {"day": "2026-01-" + d, "total_kobo": 9007199254740993}
        for d in ("01", "02", "05")
    ]
    assert _chart([rows[0], rows[0]]) == []
    assert _chart(_weekly(rows)) == [
        ("2025-12-29", "18014398509481986"),
        ("2026-01-05", "9007199254740993"),
    ]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(questions, "budget", DailyBudget())
    monkeypatch.setitem(
        app.dependency_overrides, get_store, lambda: StatementStore(tmp_path)
    )
    monkeypatch.delenv("LLM_FALLBACK_PROVIDER", raising=False)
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


def test_fallback_and_refresh(client, monkeypatch):
    calls = []

    def generate(prompt, *, provider="groq"):
        calls.append(provider)
        if provider == "groq":
            raise llm.ModelUnavailable("quota")
        return "SELECT COUNT(*) AS n FROM transactions WHERE category='rent'"

    monkeypatch.setattr(llm, "generate_sql", generate)
    monkeypatch.setenv("LLM_FALLBACK_PROVIDER", "google")
    payload = _request(client)
    first = client.post("/ask", json=payload).json()
    assert first["rows"] == [{"n": 0}]
    assert first["usage"]["providers"] == ["groq", "google"]
    assert first["usage"]["reserved"] > 0
    assert client.post(
        "/category",
        json={
            "statement_id": payload["statement_id"],
            "transaction_id": 1,
            "category": "rent",
        },
    ).is_success
    repeat = client.post("/ask", json=payload).json()
    assert repeat["rows"] == [{"n": 1}]
    assert repeat["usage"]["cached"] and repeat["usage"]["reserved"] == 0
    assert repeat["usage"]["remaining"] == first["usage"]["remaining"]
    assert calls == ["groq", "google"]
    client.post("/ask", json=_request(client))
    assert calls == ["groq", "google"] * 2
    monkeypatch.setattr(questions, "budget", DailyBudget(1700))
    assert client.post("/ask", json=_request(client)).status_code == 429
    assert calls[-1] == "groq"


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


def test_history_window_and_isolation(client, monkeypatch):
    prompts = []

    def generate(prompt):
        prompts.append(prompt)
        return "SELECT * FROM transactions LIMIT 1"

    monkeypatch.setattr(llm, "generate_sql", generate)
    payload = _request(client)
    for question in ["first-demo", "second-demo", "third-demo", "fourth-demo"]:
        payload["question"] = question
        assert client.post("/ask", json=payload).status_code == 200
    assert "first-demo" not in prompts[-1]
    assert all(q in prompts[-1] for q in ("second-demo", "third-demo", "fourth-demo"))
    assert "PRIVATE" not in prompts[-1]
    from uuid import UUID

    session = session_for("testclient", UUID(payload["statement_id"]))
    state = session.saver.get(session.config)["channel_values"]
    assert state["questions"] == ["second-demo", "third-demo", "fourth-demo"]
    assert "rows" not in state and "sql" not in state
    assert len(list(session.saver.list(session.config))) == 1
    client.post("/ask", json=_request(client))
    assert "fourth-demo" not in prompts[-1]


def test_budget_counts_repairs_and_new_statements(client, monkeypatch):
    monkeypatch.setattr(questions, "budget", DailyBudget(1700))
    calls = []
    monkeypatch.setattr(
        llm, "generate_sql", lambda prompt: calls.append(prompt) or "bad"
    )
    for _ in range(2):
        assert client.post("/ask", json=_request(client)).status_code == 429
    assert len(calls) == 1
    questions.budget.reserve("other", "hello")


def test_readable_transfer(client, monkeypatch):
    data = "Date,Description,Amount,Balance\n27-Nov-2026,TRF 123456789123 OUTWARD TO OPAY - DEMO NAME,-30000,11499.83"
    receipt = client.post("/upload", files={"file": ("test.csv", data)}).json()
    monkeypatch.setattr(llm, "generate_sql", lambda _: "SELECT * FROM transactions")
    result = client.post(
        "/ask",
        json={"statement_id": receipt["statement_id"], "question": "Payments to Demo?"},
    ).json()["answer"]
    assert "You sent ₦30,000.00" in result
    assert "Recipient: Demo Name" in result and "Bank: OPAY" in result
    assert "Date: 27 Nov 2026" in result and "Balance after: ₦11,499.83" in result
    assert all(x not in result for x in ("123456789123", "source", "id:", "00:00"))

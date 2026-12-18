from fastapi.testclient import TestClient

from app.main import app


def test_cutover(monkeypatch):
    monkeypatch.setitem(app.state._state, "maintenance", True)
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "maintenance"}
        assert client.post("/upload").status_code == 503
        assert client.get("/history").status_code == 503
        assert client.post("/account/register").status_code == 503

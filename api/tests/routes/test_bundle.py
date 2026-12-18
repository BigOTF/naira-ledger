from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import mount_site
from app.routes.health import router


def test_site_preserves_api_routes(tmp_path):
    application = FastAPI()
    application.include_router(router)
    (tmp_path / "index.html").write_text("Naira Ledger")
    mount_site(application, str(tmp_path))
    with TestClient(application) as client:
        assert client.get("/").text == "Naira Ledger"
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/.env").status_code == 404

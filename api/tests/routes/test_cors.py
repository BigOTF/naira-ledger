import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize(
    ("origin", "method", "status"),
    [
        ("http://localhost:3000", "POST", 200),
        ("http://localhost:3000", "DELETE", 400),
        ("https://example.org", "POST", 400),
    ],
)
def test_preflight(origin, method, status):
    with TestClient(app) as client:
        response = client.options(
            "/upload",
            headers={"Origin": origin, "Access-Control-Request-Method": method},
        )
        assert response.status_code == status
        if status == 200:
            assert response.headers["access-control-allow-origin"] == origin
        if origin == "https://example.org":
            assert "access-control-allow-origin" not in response.headers

"""Isolated API for the browser suite. Never call a provider here."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import uvicorn
from fastapi.middleware.cors import CORSMiddleware

from app import llm
from app.db.storage import StatementStore
from app.main import app
from app.routes.dependencies import get_store


def generate(prompt: str) -> str:
    if "no such column" not in prompt or "missing_amount" not in prompt:
        return "SELECT missing_amount FROM transactions"
    return """SELECT SUM(amount_kobo) AS transport_kobo FROM transactions
              WHERE direction='debit' AND category='transport'
              AND date >= '2025-10-01' AND date < '2025-11-01'"""


if __name__ == "__main__":
    with TemporaryDirectory() as directory, patch.object(llm, "generate_sql", generate):
        app.dependency_overrides[get_store] = lambda: StatementStore(Path(directory))
        server = CORSMiddleware(
            app,
            allow_origins=["http://localhost:3100"],
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
        )
        uvicorn.run(server, host="127.0.0.1", port=8100)

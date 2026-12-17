"""Isolated API for the browser suite. Never call a provider here."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import uvicorn
from fastapi.middleware.cors import CORSMiddleware

from app import llm
from app.main import app
from app.routes.dependencies import get_root


def generate(prompt: str) -> str:
    if "no such column" not in prompt or "missing_amount" not in prompt:
        return "SELECT missing_amount FROM transactions"
    return """SELECT SUM(amount_kobo) AS transport_kobo FROM transactions
              WHERE direction='debit' AND category='transport'
              AND date >= '2025-10-01' AND date < '2025-11-01'"""


if __name__ == "__main__":
    os.environ.pop("DATABASE_URL", None)
    app.state.origin = "http://localhost:3100"
    with TemporaryDirectory() as directory, patch.object(llm, "generate_sql", generate):
        app.dependency_overrides[get_root] = lambda: Path(directory)
        server = CORSMiddleware(
            app,
            allow_origins=["http://localhost:3100"],
            allow_methods=["GET", "POST"],
            allow_credentials=True,
            allow_headers=["Content-Type", "Authorization", "X-Ledger"],
        )
        uvicorn.run(server, host="127.0.0.1", port=8100)

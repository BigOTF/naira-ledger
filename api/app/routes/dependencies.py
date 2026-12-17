from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException

from app.db.storage import StatementStore
from app.models.transactions import StoredTransaction


def get_store() -> StatementStore:
    return StatementStore(Path(__file__).resolve().parents[2] / "statements")


Store = Annotated[StatementStore, Depends(get_store)]


def _rows(statement_id: UUID, store: Store) -> list[StoredTransaction]:
    try:
        return store.read(statement_id)
    except FileNotFoundError:
        raise HTTPException(404, "Statement not found") from None


Rows = Annotated[list[StoredTransaction], Depends(_rows)]

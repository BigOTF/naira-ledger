from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from pydantic import BaseModel

from app.flags import Flag, find_flags
from app.ingest import parse_csv
from app.storage import StatementStore, StoredTransaction

router = APIRouter()
MAX_FILE_BYTES = 2 * 1024 * 1024


class Receipt(BaseModel):
    statement_id: UUID
    transaction_count: int


class Page(BaseModel):
    items: list[StoredTransaction]
    total: int


def get_store() -> StatementStore:
    return StatementStore(Path(__file__).resolve().parents[1] / "statements")


Store = Annotated[StatementStore, Depends(get_store)]


def _rows(statement_id: UUID, store: Store) -> list[StoredTransaction]:
    try:
        return store.read(statement_id)
    except FileNotFoundError:
        raise HTTPException(404, "Statement not found") from None


Rows = Annotated[list[StoredTransaction], Depends(_rows)]


@router.post("/upload", status_code=201)
def upload(file: UploadFile, store: Store) -> Receipt:
    data = file.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(413, "CSV exceeds 2 MiB")
    try:
        rows = parse_csv(data)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    return Receipt(statement_id=store.save(rows), transaction_count=len(rows))


@router.get("/transactions")
def transactions(
    rows: Rows,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Page:
    return Page(items=rows[offset : offset + limit], total=len(rows))


@router.get("/flags")
def flags(rows: Rows) -> list[Flag]:
    return find_flags(rows)

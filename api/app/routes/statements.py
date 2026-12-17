from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, UploadFile

from app.constants.limits import MAX_FILE_BYTES
from app.models.transactions import Flag
from app.routes.dependencies import Rows, Store
from app.schemas.statements import Page, Receipt
from app.services.flags import find_flags
from app.services.ingest import parse_csv

router = APIRouter()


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

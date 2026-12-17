from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel

from app.constants.limits import MAX_FILE_BYTES
from app.models.transactions import Flag
from app.routes.dependencies import Rows, Store
from app.schemas.statements import Page, Receipt
from app.services.categorise import CATEGORIES
from app.services.chat_memory import forget
from app.services.flags import find_flags
from app.services.ingest import parse_csv
from app.services.pdf import PasswordRequired, parse_pdf
from app.services.reports import report

router = APIRouter()


class Retention(BaseModel):
    statement_id: UUID
    action: Literal["delete", "schedule"]
    days: Literal[0, 1, 7, 30] = 0


@router.post("/privacy")
def privacy(change: Retention, store: Store):
    key = change.statement_id
    if change.action == "delete":
        if store.delete(key):
            forget(key)
            return {"deleted": True}
    elif store.schedule(key, change.days):
        return {"days": change.days}
    raise HTTPException(404, "Statement not found")


class Correction(BaseModel):
    statement_id: UUID
    transaction_id: int
    category: str


@router.post("/category")
def correct(change: Correction, store: Store):
    if change.category not in CATEGORIES:
        raise HTTPException(422, "Unknown category")
    if not store.set_category(
        change.statement_id, change.transaction_id, change.category
    ):
        raise HTTPException(404, "Transaction not found")
    return {"category": change.category}


@router.post("/upload", status_code=201)
def upload(
    file: UploadFile, store: Store, password: Annotated[str, Form()] = ""
) -> Receipt:
    data = file.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(413, "Statement exceeds 2 MiB")
    name = (file.filename or "").lower()
    if not name.endswith((".csv", ".pdf")):
        raise HTTPException(415, "Choose a CSV or PDF statement.")
    try:
        rows = parse_pdf(data, password) if name.endswith(".pdf") else parse_csv(data)
    except PasswordRequired:
        message = (
            "Incorrect PDF password. Try again."
            if password
            else "Enter the PDF password."
        )
        raise HTTPException(
            422, detail={"code": "pdf_password", "message": message}
        ) from None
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


@router.get("/report")
def download(rows: Rows, kind: Literal["pdf", "xlsx"]) -> Response:
    return Response(
        report(rows, kind),
        media_type="application/pdf"
        if kind == "pdf"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="statement.{kind}"',
        },
    )


@router.get("/flags")
def flags(rows: Rows) -> list[Flag]:
    return find_flags(rows)

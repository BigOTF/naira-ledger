from uuid import UUID

from pydantic import BaseModel

from app.models.transactions import StoredTransaction


class Receipt(BaseModel):
    statement_id: UUID
    transaction_count: int


class Page(BaseModel):
    items: list[StoredTransaction]
    total: int

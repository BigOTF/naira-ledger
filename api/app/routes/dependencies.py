import os
import re
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request

from app.db.accounts import Accounts, digest
from app.db.engine import postgres
from app.db.storage import StatementStore
from app.db.vault import Vault
from app.models.transactions import StoredTransaction
from app.services.chat_memory import forget

ROOT = Path(__file__).resolve().parents[2] / "statements"


def get_root() -> Path:
    return ROOT


def get_accounts(root: Annotated[Path, Depends(get_root)]) -> Accounts:
    if root == ROOT and os.getenv("DATABASE_URL"):
        return Accounts(root, postgres())
    return Accounts(root)


Auth = Annotated[Accounts, Depends(get_accounts)]


def get_store(auth: Auth, request: Request) -> StatementStore:
    token = request.cookies.get("ledger")
    guest = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if token:
        identity = auth.identity(token)
        if not identity:
            raise HTTPException(401, "Session expired. Sign in again.")
        owner = identity.owner
    elif re.fullmatch(r"guest-[a-f0-9]{64}", guest):
        owner = "guest-" + digest(guest)
    else:
        raise HTTPException(401, "Sign in or use a guest session.")
    if auth.db.dialect.name == "postgresql":
        return Vault(auth.db, owner)
    for folder in auth.root.iterdir():
        if (
            folder.name != owner
            and re.fullmatch(r"(?:guest-[a-f0-9]{64}|[a-f0-9]{32})", folder.name)
            and not folder.is_symlink()
            and folder.is_dir()
        ):
            for key in StatementStore(folder).purge():
                forget(key)
    return StatementStore(auth.root / owner)


def active_store(
    store: Annotated[StatementStore, Depends(get_store)],
) -> StatementStore:
    for key in store.purge():
        forget(key)
    return store


Store = Annotated[StatementStore, Depends(active_store)]


def _rows(statement_id: UUID, store: Store) -> list[StoredTransaction]:
    try:
        return store.read(statement_id)
    except FileNotFoundError:
        raise HTTPException(404, "Statement not found") from None


Rows = Annotated[list[StoredTransaction], Depends(_rows)]

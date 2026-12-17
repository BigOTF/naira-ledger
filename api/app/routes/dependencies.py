import re
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.accounts import Accounts, digest
from app.db.storage import StatementStore
from app.models.transactions import StoredTransaction
from app.services.chat_memory import forget


def get_root() -> Path:
    return Path(__file__).resolve().parents[2] / "statements"


def get_accounts(root: Annotated[Path, Depends(get_root)]) -> Accounts:
    return Accounts(root)


def bearer(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
) -> str:
    return credentials.credentials


Token = Annotated[str, Depends(bearer)]
Auth = Annotated[Accounts, Depends(get_accounts)]


def get_store(auth: Auth, token: Token) -> StatementStore:
    if re.fullmatch(r"guest-[a-f0-9]{64}", token):
        owner = "guest-" + digest(token)
    else:
        owner = auth.owner(token)
        if not owner:
            raise HTTPException(401, "Session expired. Sign in again.")
    # Guests may close their tab before the scheduled deletion date.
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

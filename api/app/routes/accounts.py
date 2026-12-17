from contextlib import closing
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, SecretStr

from app.routes.dependencies import Auth, Store, Token

router = APIRouter()


class Credentials(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_-]{3,32}$")
    password: SecretStr = Field(min_length=12, max_length=128)


@router.post("/account/{action}")
def authenticate(
    action: Literal["register", "login"],
    credentials: Credentials,
    auth: Auth,
    response: Response,
):
    response.headers["Cache-Control"] = "no-store"
    token = auth.authenticate(
        credentials.username.lower(),
        credentials.password.get_secret_value(),
        register=action == "register",
    )
    if not token:
        raise HTTPException(401, "Username unavailable or credentials invalid.")
    return {"token": token}


@router.post("/logout")
def logout(auth: Auth, token: Token):
    auth.logout(token)
    return {"signed_out": True}


@router.get("/history")
def history(store: Store, response: Response):
    response.headers["Cache-Control"] = "no-store"
    items = []
    for path in store.root.glob("*.db"):
        if path.name.endswith(".pending.db"):
            continue
        try:
            key = UUID(path.stem)
            with closing(store.connect(key)) as db:
                count, first, last = db.execute(
                    "SELECT COUNT(*),MIN(date),MAX(date) FROM transactions"
                ).fetchone()
            marker = path.with_suffix(".expires")
            items.append(
                {
                    "statement_id": key,
                    "transaction_count": count,
                    "first": first[:10],
                    "last": last[:10],
                    "expires": int(marker.read_text()) if marker.exists() else None,
                }
            )
        except (FileNotFoundError, ValueError):
            continue
    return sorted(items, key=lambda item: item["last"], reverse=True)

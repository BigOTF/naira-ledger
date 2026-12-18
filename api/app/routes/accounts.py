import os
from contextlib import closing
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr

from app.routes.dependencies import Auth, Store

router = APIRouter()


class Credentials(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_-]{3,32}$")
    password: SecretStr = Field(min_length=10, max_length=128)
    code: SecretStr | None = None


@router.post("/account/{action}")
def authenticate(
    action: Literal["register", "login", "reset"],
    credentials: Credentials,
    auth: Auth,
    request: Request,
    response: Response,
):
    response.headers["Cache-Control"] = "no-store"
    if not auth.allowed(request.client.host if request.client else "local"):
        raise HTTPException(429, "Too many attempts. Try again in ten minutes.")
    name = credentials.username.lower()
    password = credentials.password.get_secret_value()
    if action == "reset" and (
        not credentials.code
        or not auth.reset(name, password, credentials.code.get_secret_value())
    ):
        raise HTTPException(401, "Invalid recovery details.")
    result = auth.authenticate(name, password, register=action == "register")
    if not result:
        raise HTTPException(401, "Username unavailable or credentials invalid.")
    token, code = result
    if old := request.cookies.get("ledger"):
        auth.logout(old)
    response.set_cookie(
        "ledger",
        token,
        httponly=True,
        secure=bool(os.getenv("DATABASE_URL")) or request.url.scheme == "https",
        samesite="strict",
        max_age=43200,
    )
    return {"username": name, "recovery_code": code}


@router.get("/session")
def session(request: Request, auth: Auth, response: Response):
    response.headers["Cache-Control"] = "no-store"
    token = request.cookies.get("ledger")
    user = auth.identity(token) if token else None
    if token and not user:
        response.delete_cookie("ledger")
    return {"username": user.name if user else None}


@router.post("/logout")
def logout(auth: Auth, request: Request, response: Response):
    if token := request.cookies.get("ledger"):
        auth.logout(token)
    response.delete_cookie("ledger")
    return {"signed_out": True}


@router.get("/history")
def history(store: Store, response: Response):
    response.headers["Cache-Control"] = "no-store"
    items = []
    for key, expiry in store.entries():
        try:
            with closing(store.connect(key)) as db:
                count, first, last = db.execute(
                    "SELECT COUNT(*),MIN(date),MAX(date) FROM transactions"
                ).fetchone()
            items.append(
                {
                    "statement_id": key,
                    "transaction_count": count,
                    "first": first[:10],
                    "last": last[:10],
                    "expires": expiry,
                }
            )
        except FileNotFoundError:
            continue
    return sorted(items, key=lambda item: item["last"], reverse=True)

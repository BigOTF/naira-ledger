from hmac import compare_digest
from secrets import token_hex
from time import time

import sqlalchemy as sa
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr

from app.db.accounts import digest, verifier
from app.db.engine import mailboxes as box
from app.db.engine import recovery, users
from app.routes.dependencies import Auth
from app.services import mail

router = APIRouter(prefix="/account/email", include_in_schema=False)


class Enroll(BaseModel):
    email: str = Field(
        max_length=254, pattern=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    )
    password: SecretStr = Field(max_length=128)


class Confirm(BaseModel):
    code: SecretStr = Field(max_length=64)


class Forgot(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_-]{3,32}$")


def check(auth, request):
    if not mail.enabled():
        raise HTTPException(503)
    if not auth.allowed("mail:" + (request.client.host if request.client else "local")):
        raise HTTPException(429)


def current(auth, request):
    user = auth.identity(request.cookies.get("ledger", ""))
    if not user:
        raise HTTPException(401)
    return user.owner


@router.get("")
def status(auth: Auth, request: Request):
    user = auth.identity(request.cookies.get("ledger", ""))
    with auth.db.connect() as db:
        linked = user and db.scalar(
            sa.select(box.c.email).where(box.c.owner == user.owner)
        )
    return {"enabled": mail.enabled(), "verified": bool(linked)}


@router.post("/start")
def start(data: Enroll, auth: Auth, request: Request):
    check(auth, request)
    owner = current(auth, request)
    code = token_hex(8)
    with auth.db.begin() as db:
        user = db.execute(
            sa.select(users).where(users.c.owner == owner).with_for_update()
        ).one()
        if not compare_digest(
            verifier(data.password.get_secret_value(), user.salt), user.verifier
        ):
            raise HTTPException(401)
        values = {
            "pending": data.email, "challenge": digest(code), "verify_until": int(time()) + 900
        }
        if not db.execute(
            box.update().where(box.c.owner == owner).values(**values)
        ).rowcount:
            db.execute(box.insert().values(owner=owner, **values))
    if not mail.send(data.email, code, "verify your recovery email"):
        raise HTTPException(503)
    return {"sent": True}


@router.post("/confirm")
def confirm(data: Confirm, auth: Auth, request: Request):
    check(auth, request)
    owner = current(auth, request)
    with auth.db.begin() as db:
        db.execute(
            sa.select(users.c.owner).where(users.c.owner == owner).with_for_update()
        )
        updated = db.execute(
            box.update()
            .where(
                box.c.owner == owner,
                box.c.challenge == digest(data.code.get_secret_value()),
                box.c.verify_until > int(time()),
            )
            .values(email=box.c.pending, pending=None, challenge=None, reset_hash=None)
        )
        if not updated.rowcount:
            raise HTTPException(400)
        db.execute(recovery.delete().where(recovery.c.owner == owner))
    return {"verified": True}


def dispatch(auth, name):
    code = token_hex(8)
    with auth.db.begin() as db:
        owner = db.scalar(
            sa.select(users.c.owner).where(users.c.name == name).with_for_update()
        )
        address = db.scalar(sa.select(box.c.email).where(box.c.owner == owner))
        if not address:
            return
        db.execute(
            box.update()
            .where(box.c.owner == owner)
            .values(reset_hash=digest(code), reset_until=int(time()) + 900)
        )
    mail.send(address, code, "reset your password")


@router.post("/forgot")
def forgot(data: Forgot, auth: Auth, request: Request, tasks: BackgroundTasks):
    check(auth, request)
    name = data.username.lower()
    if auth.allowed("forgot:" + name):
        tasks.add_task(dispatch, auth, name)
    return {"accepted": True}

"""Owner-scoped encrypted statement snapshots. No generated SQL reaches PostgreSQL."""

import base64
import os
import sqlite3
from contextlib import closing
from dataclasses import asdict
from time import time
from uuid import UUID, uuid4

import sqlalchemy as sa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.db.engine import vault
from app.db.storage import _SCHEMA, StatementStore
from app.services.categorise import categorise


def cipher():
    secret = os.environ["STATEMENT_KEY"]
    key = (
        bytes.fromhex(secret)
        if len(secret) == 64
        else base64.b64decode(secret, validate=True)
    )
    if len(key) != 32:
        raise ValueError("STATEMENT_KEY requires 32 bytes encoded as hex or base64")
    return AESGCM(key)


class Vault(StatementStore):
    def __init__(self, engine, owner):
        self.engine = engine
        self.owner = owner
        self.cipher = cipher()

    def scope(self, key):
        return sa.and_(
            vault.c.owner == self.owner,
            vault.c.id == str(key),
            sa.or_(vault.c.expires.is_(None), vault.c.expires > int(time())),
        )

    def seal(self, key, db):
        nonce = os.urandom(12)
        return nonce + self.cipher.encrypt(
            nonce, db.serialize(), f"{self.owner}/{key}".encode()
        )

    def unpack(self, key, payload):
        content = self.cipher.decrypt(
            payload[:12], payload[12:], f"{self.owner}/{key}".encode()
        )
        db = sqlite3.connect(":memory:")
        db.deserialize(content)
        db.row_factory = sqlite3.Row
        return db

    def save(self, rows):
        if not rows:
            raise ValueError("Empty statement")
        key = uuid4()
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute(_SCHEMA)
            db.executemany(
                """INSERT INTO transactions
              (source_line,date,description,amount_kobo,direction,balance_kobo,category)
              VALUES (:source_line,:date,:description,:amount_kobo,:direction,:balance_kobo,:category)""",
                (
                    asdict(r)
                    | {
                        "date": r.date.isoformat(),
                        "category": categorise(r.description),
                    }
                    for r in rows
                ),
            )
            db.commit()
            with self.engine.begin() as conn:
                conn.execute(
                    vault.insert().values(
                        id=str(key), owner=self.owner, payload=self.seal(key, db)
                    )
                )
        return key

    def connect(self, statement_id):
        with self.engine.connect() as conn:
            data = conn.scalar(
                sa.select(vault.c.payload).where(self.scope(statement_id))
            )
        if data is None:
            raise FileNotFoundError("Statement not found")
        db = self.unpack(statement_id, data)
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        return db

    def set_category(self, statement_id, transaction_id, category):
        scope = self.scope(statement_id)
        with self.engine.begin() as conn:
            payload = conn.scalar(
                sa.select(vault.c.payload).where(scope).with_for_update()
            )
            if payload is None:
                return False
            with closing(self.unpack(statement_id, payload)) as db:
                if not db.execute(
                    "UPDATE transactions SET category=? WHERE id=?",
                    (category, transaction_id),
                ).rowcount:
                    return False
                db.commit()
                conn.execute(
                    vault.update()
                    .where(scope)
                    .values(payload=self.seal(statement_id, db))
                )
                return True

    def delete(self, key):
        with self.engine.begin() as conn:
            return conn.execute(vault.delete().where(self.scope(key))).rowcount == 1

    def schedule(self, key, days):
        expires = int(time()) + days * 86400 if days else None
        with self.engine.begin() as conn:
            return (
                conn.execute(
                    vault.update().where(self.scope(key)).values(expires=expires)
                ).rowcount
                == 1
            )

    def purge(self):
        with self.engine.begin() as conn:
            return [
                UUID(v)
                for v in conn.scalars(
                    vault.delete()
                    .where(vault.c.expires <= int(time()))
                    .returning(vault.c.id)
                )
            ]

    def entries(self):
        with self.engine.connect() as conn:
            return [
                (UUID(r.id), r.expires)
                for r in conn.execute(
                    sa.select(vault.c.id, vault.c.expires).where(
                        vault.c.owner == self.owner
                    )
                )
            ]

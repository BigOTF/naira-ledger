"""Run with uv run --with pgserver pytest tests/db/test_postgres.py."""

import os
import sqlite3
from contextlib import closing
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from cryptography.exceptions import InvalidTag

from app.db.accounts import Accounts
from app.db.engine import postgres, vault
from app.db.import_legacy import migrate
from app.db.storage import StatementStore
from app.db.vault import Vault
from app.security.sql_guard import run_query
from app.services.ingest import parse_csv


def exercise(tmp_path, engine, monkeypatch):
    monkeypatch.setenv("STATEMENT_KEY", os.urandom(32).hex())
    old = Accounts(tmp_path)
    token, code = old.authenticate("example", "synthetic-password", register=True)
    owner = old.identity(token).owner
    rows = parse_csv(
        b"Date,Description,Amount\n01/10/2025,PRIVATE-NARRATION,-90071992547409.93"
    )
    original = StatementStore(tmp_path / owner)
    key = original.save(rows)
    migrate(tmp_path, engine)
    with pytest.raises(ValueError):
        migrate(tmp_path, engine)
    accounts = Accounts(tmp_path, engine)
    assert accounts.allowed("test")
    assert accounts.authenticate("example", "synthetic-password", register=False)
    assert accounts.reset("example", "another-password", code)
    store = Vault(engine, owner)
    assert original.read(key) == store.read(key)
    with engine.connect() as conn:
        assert b"PRIVATE-NARRATION" not in conn.scalar(sa.select(vault.c.payload))
    other = Vault(engine, "other")
    with pytest.raises(FileNotFoundError):
        other.read(key)
    assert not other.delete(key)
    assert not other.set_category(key, 1, "fees")
    assert store.set_category(key, 1, "rent")
    assert store.read(key)[0].category == "rent"
    second = store.save(rows)
    assert run_query(store, second, "SELECT amount_kobo FROM transactions") == [
        {"amount_kobo": 9007199254740993}
    ]
    with closing(store.connect(second)) as db, pytest.raises(sqlite3.OperationalError):
        db.execute("DELETE FROM transactions")
    assert store.schedule(key, 1)
    with engine.begin() as conn:
        conn.execute(vault.update().where(vault.c.id == str(key)).values(expires=1))
    assert store.purge() == [key]
    monkeypatch.setenv("STATEMENT_KEY", os.urandom(32).hex())
    with pytest.raises(InvalidTag):
        Vault(engine, owner).read(second)
    assert store.delete(second)
    assert not store.delete(uuid4())


def test_encrypted_snapshot(tmp_path, monkeypatch):
    from app.db.engine import metadata

    engine = sa.create_engine("sqlite://")
    metadata.create_all(engine)
    exercise(tmp_path, engine, monkeypatch)


def test_postgresql(tmp_path, monkeypatch):
    pgserver = pytest.importorskip("pgserver")
    server = pgserver.get_server(tmp_path / "pg")
    try:
        monkeypatch.setenv("DATABASE_URL", server.get_uri())
        postgres.cache_clear()
        command.upgrade(Config("alembic.ini"), "head")
        exercise(tmp_path, postgres(), monkeypatch)
    finally:
        postgres().dispose()
        postgres.cache_clear()
        server.cleanup()

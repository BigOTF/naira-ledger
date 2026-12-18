import os
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from cryptography.exceptions import InvalidTag

from app.db.accounts import Accounts
from app.db.engine import database_url, postgres
from app.db.neon import copy_database, destination
from app.db.vault import Vault
from app.services.ingest import parse_csv


def test_direct_tls(monkeypatch):
    url = (
        "postgresql://user:example@ep-test.region.aws.neon.tech/neondb?sslmode=require"
    )
    monkeypatch.setenv("NEON_DATABASE_URL", url)
    monkeypatch.setenv("DATABASE_URL", url)
    assert database_url() == destination(url)
    assert destination(url).query["sslmode"] == "verify-full"
    assert Path(destination(url).query["sslrootcert"]).is_file()
    for bad in [
        url.replace("ep-test", "ep-test-pooler"),
        url.replace("neon.tech", "example.org"),
        url + "&host=example.org",
    ]:
        with pytest.raises(ValueError):
            destination(bad)


def test_transfer(tmp_path, monkeypatch):
    pgserver = pytest.importorskip("pgserver")
    server = pgserver.get_server(tmp_path / "pg")
    monkeypatch.setenv("DATABASE_URL", server.get_uri())
    postgres.cache_clear()
    source = postgres()
    name = "test_" + uuid4().hex
    target = sa.create_engine(source.url.set(database=name))
    try:
        with source.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
            db.exec_driver_sql("CREATE DATABASE " + name)
        command.upgrade(Config("alembic.ini"), "head")
        secret = os.urandom(32).hex()
        monkeypatch.setenv("STATEMENT_KEY", secret)
        users = Accounts(tmp_path, source)
        token, _ = users.authenticate("demo", "test-password", register=True)
        owner = users.identity(token).owner
        original = Vault(source, owner)
        key = original.save(
            parse_csv(b"Date,Description,Amount\n01/10/2025,DEMO,-10.15")
        )
        monkeypatch.setenv("STATEMENT_KEY", os.urandom(32).hex())
        with pytest.raises(InvalidTag):
            copy_database(source, target)
        assert not sa.inspect(target).get_table_names()
        monkeypatch.setenv("STATEMENT_KEY", secret)
        assert copy_database(source, target) == 4
        assert Accounts(tmp_path, target).identity(token).owner == owner
        assert Vault(target, owner).read(key) == original.read(key)
        with pytest.raises(ValueError, match="empty"):
            copy_database(source, target)
    finally:
        source.dispose()
        target.dispose()
        postgres.cache_clear()
        server.cleanup()

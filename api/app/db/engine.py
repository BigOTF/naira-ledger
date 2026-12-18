"""Connection pools and the relational storage schema."""

import os
from functools import lru_cache
from pathlib import Path

import sqlalchemy as sa
from dotenv import load_dotenv
from sqlalchemy.pool import NullPool

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
metadata = sa.MetaData()
users = sa.Table(
    "users",
    metadata,
    sa.Column("name", sa.Text, primary_key=True),
    sa.Column("owner", sa.Text, unique=True, nullable=False),
    sa.Column("salt", sa.LargeBinary, nullable=False),
    sa.Column("verifier", sa.LargeBinary, nullable=False),
)
sessions = sa.Table(
    "sessions",
    metadata,
    sa.Column("hash", sa.Text, primary_key=True),
    sa.Column("owner", sa.Text, index=True, nullable=False),
    sa.Column("expires", sa.BigInteger, nullable=False),
)
recovery = sa.Table(
    "recovery",
    metadata,
    sa.Column("owner", sa.Text, primary_key=True),
    sa.Column("digest", sa.Text, nullable=False),
)
mailboxes = sa.Table(
    "mailboxes",
    metadata,
    sa.Column("owner", sa.Text, primary_key=True),
    sa.Column("email", sa.Text),
    sa.Column("pending", sa.Text),
    sa.Column("challenge", sa.Text),
    sa.Column("verify_until", sa.BigInteger),
    sa.Column("reset_hash", sa.Text),
    sa.Column("reset_until", sa.BigInteger),
)
activity = sa.Table(
    "activity",
    metadata,
    sa.Column("day", sa.Text, primary_key=True),
    sa.Column("event", sa.Text, primary_key=True),
    sa.Column("outcome", sa.Text, primary_key=True),
    sa.Column("hits", sa.BigInteger, nullable=False),
    sa.Column("elapsed", sa.BigInteger, nullable=False),
    sa.Column("tokens", sa.BigInteger, nullable=False),
    sa.Column("reported", sa.BigInteger, nullable=False),
)
limits = sa.Table(
    "auth_limits",
    metadata,
    sa.Column("bucket", sa.Text, primary_key=True),
    sa.Column("attempts", sa.Integer, nullable=False),
    sa.Column("expires", sa.BigInteger, nullable=False),
)
vault = sa.Table(
    "statements",
    metadata,
    sa.Column("id", sa.Text, primary_key=True),
    sa.Column("owner", sa.Text, index=True, nullable=False),
    sa.Column("expires", sa.BigInteger, index=True),
    sa.Column("payload", sa.LargeBinary, nullable=False),
)


def database_url():
    value = os.environ["DATABASE_URL"]
    if value and value == os.getenv("NEON_DATABASE_URL"):
        from app.db.neon import destination

        return destination(value)
    url = sa.make_url(value)
    if url.get_backend_name() not in {"postgres", "postgresql"}:
        raise ValueError("DATABASE_URL must point to PostgreSQL")
    return url.set(drivername="postgresql+psycopg")


@lru_cache(maxsize=1)
def postgres():
    return sa.create_engine(
        database_url(),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=2,
        hide_parameters=True,
    )


def local(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    engine = sa.create_engine(
        sa.URL.create("sqlite", database=str(root / "accounts.db")),
        poolclass=NullPool,
        hide_parameters=True,
    )
    metadata.create_all(engine)
    return engine

"""One-time offline transfer from Render to a fresh Neon database."""

import os
from itertools import zip_longest

import certifi
import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.db.engine import metadata, postgres, vault
from app.db.vault import cipher


def destination(value: str) -> sa.URL:
    url = sa.make_url(value)
    if (
        url.get_backend_name() not in {"postgres", "postgresql"}
        or not url.host
        or not url.host.endswith(".neon.tech")
        or "-pooler." in url.host
        or not url.password
        or not url.database
        or set(url.query) - {"sslmode", "channel_binding"}
    ):
        raise ValueError("Provide a direct Neon PostgreSQL connection string")
    return url.set(drivername="postgresql+psycopg").update_query_dict(
        {"sslmode": "verify-full", "sslrootcert": certifi.where()}
    )


def copy_database(source: sa.Engine, target: sa.Engine) -> int:
    """Run while the application is in maintenance mode. DDL rolls back with data."""
    head = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
    key = cipher()
    with source.begin() as old, target.begin() as new:
        if sa.inspect(new).get_table_names(schema="public"):
            raise ValueError("Destination must be empty")
        if set(sa.inspect(old).get_table_names(schema="public")) != set(
            metadata.tables
        ) | {"alembic_version"}:
            raise ValueError("Unexpected source schema")
        if (
            old.execute(sa.text("SELECT version_num FROM alembic_version")).scalar_one()
            != head
        ):
            raise ValueError("Upgrade source before copying")
        old.execute(sa.text("SET LOCAL lock_timeout = '10s'"))
        old.execute(
            sa.text("LOCK TABLE " + ", ".join(metadata.tables) + " IN SHARE MODE")
        )
        metadata.create_all(new, checkfirst=False)
        total = 0
        for table in metadata.sorted_tables:
            # Compare text keys in byte order even when server locales differ.
            query = table.select().order_by(
                *(column.collate("C") for column in table.primary_key.columns)
            )
            batch = 1 if table is vault else 250
            with old.execution_options(yield_per=batch).execute(query) as rows:
                for group in rows.mappings().partitions(batch):
                    new.execute(table.insert(), [dict(r) for r in group])
                    total += len(group)
            with (
                old.execute(query) as left,
                new.execution_options(yield_per=batch).execute(query) as right,
            ):
                for original, copied in zip_longest(left, right):
                    if original != copied:
                        raise ValueError("Row verification failed")
                    if table is vault:
                        data = copied.payload
                        key.decrypt(
                            data[:12], data[12:], f"{copied.owner}/{copied.id}".encode()
                        )
            new.execution_options(yield_per=0, stream_results=False)
        new.execute(
            sa.text(
                "CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)"
            )
        )
        new.execute(
            sa.text("INSERT INTO alembic_version VALUES (:head)"), {"head": head}
        )
    return total


def preflight():
    target = sa.create_engine(
        destination(os.environ["NEON_DATABASE_URL"]), hide_parameters=True
    )
    try:
        with target.connect() as conn:
            if sa.inspect(conn).get_table_names(schema="public"):
                raise ValueError("Destination must be empty")
            conn.execute(sa.text("CREATE TABLE public.ledger_check (id integer)"))
            conn.rollback()
    finally:
        target.dispose()


def main():
    target = sa.create_engine(
        destination(os.environ["NEON_DATABASE_URL"]), hide_parameters=True
    )
    try:
        copy_database(postgres(), target)
    finally:
        target.dispose()
    print("Neon transfer verified and committed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # noqa: BLE001 - keep credentials and row data out of deployment logs
        raise SystemExit(
            f"Neon transfer stopped ({type(error).__name__}). Check configuration and destination before retrying."
        ) from None

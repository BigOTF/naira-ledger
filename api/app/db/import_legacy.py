"""Offline copy to an empty PostgreSQL database after migrations. No local deletions."""

import sqlite3
from contextlib import closing
from pathlib import Path

from app.db.engine import postgres, recovery, users, vault
from app.db.storage import StatementStore
from app.db.vault import Vault


def migrate(root: Path, engine):
    with (
        closing(
            sqlite3.connect((root / "accounts.db").as_uri() + "?mode=ro", uri=True)
        ) as old,
        engine.begin() as db,
    ):
        old.row_factory = sqlite3.Row
        if (
            db.execute(users.select().limit(1)).first()
            or db.execute(vault.select().limit(1)).first()
        ):
            raise ValueError("Import requires an empty target")
        for row in old.execute("SELECT name,owner,salt,verifier FROM users"):
            db.execute(users.insert().values(**dict(row)))
            owner = row["owner"]
            store = StatementStore(root / owner)
            target = Vault(engine, owner)
            for key, expiry in store.entries():
                with closing(store.connect(key)) as snapshot:
                    db.execute(
                        vault.insert().values(
                            id=str(key),
                            owner=owner,
                            expires=expiry,
                            payload=target.seal(key, snapshot),
                        )
                    )
        if old.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='recovery'"
        ).fetchone():
            for row in old.execute("SELECT owner,digest FROM recovery"):
                db.execute(recovery.insert().values(**dict(row)))


if __name__ == "__main__":
    migrate(Path(__file__).resolve().parents[2] / "statements", postgres())

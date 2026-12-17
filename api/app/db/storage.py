import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from app.models.transactions import StoredTransaction, Transaction
from app.services.categorise import categorise

_SCHEMA = """
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY,
    source_line INTEGER NOT NULL UNIQUE,
    date TEXT NOT NULL,
    description TEXT NOT NULL,
    amount_kobo INTEGER NOT NULL CHECK(amount_kobo > 0),
    direction TEXT NOT NULL CHECK(direction IN ('debit','credit')),
    balance_kobo INTEGER,
    category TEXT NOT NULL
) STRICT
"""


class StatementStore:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def save(self, rows: list[Transaction]) -> UUID:
        if not rows:
            raise ValueError("Empty statement")
        self.root.mkdir(parents=True, exist_ok=True)
        key = uuid4()
        target = self.root / f"{key}.db"
        pending = target.with_suffix(".pending.db")
        pending.touch(mode=0o600, exist_ok=False)
        try:
            with closing(sqlite3.connect(pending, autocommit=False)) as db, db:
                db.execute(_SCHEMA)
                db.executemany(
                    """INSERT INTO transactions
                    (source_line,date,description,amount_kobo,direction,balance_kobo,category)
                    VALUES (:source_line,:date,:description,:amount_kobo,:direction,:balance_kobo,:category)""",
                    (
                        asdict(row)
                        | {
                            "date": row.date.isoformat(),
                            "category": categorise(row.description),
                        }
                        for row in rows
                    ),
                )
            pending.rename(target)
        finally:
            pending.unlink(missing_ok=True)
        return key

    def set_category(self, statement_id: UUID, transaction_id: int, category: str) -> bool:
        path = self.root / f"{statement_id}.db"
        if not path.is_file() or path.is_symlink():
            return False
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, db:
            return db.execute(
                "UPDATE transactions SET category=? WHERE id=?", (category, transaction_id)
            ).rowcount == 1

    def connect(self, statement_id: UUID) -> sqlite3.Connection:
        if not isinstance(statement_id, UUID):
            raise TypeError("Expected a UUID")
        path = self.root / f"{statement_id}.db"
        if not path.is_file() or path.is_symlink():
            raise FileNotFoundError("Statement not found")
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        return db

    def read(self, statement_id: UUID) -> list[StoredTransaction]:
        with closing(self.connect(statement_id)) as db:
            return [
                StoredTransaction(
                    **(dict(row) | {"date": datetime.fromisoformat(row["date"])})
                )
                for row in db.execute("SELECT * FROM transactions ORDER BY id")
            ]

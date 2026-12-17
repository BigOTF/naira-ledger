import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest

from app.db.storage import StatementStore
from app.security.sql_guard import _authorise, run_query
from app.services.ingest import parse_csv


@pytest.fixture
def statement(tmp_path):
    store = StatementStore(tmp_path)
    data = (Path(__file__).parents[1] / "fixtures" / "signed.csv").read_bytes()
    return store, store.save(parse_csv(data))


def test_aggregate(statement):
    assert run_query(
        *statement,
        """SELECT category, SUM(amount_kobo) AS spent, COUNT(*) AS n
    FROM transactions WHERE direction='debit' AND date >= '2025-10-01' AND date < '2025-11-01'
    GROUP BY category ORDER BY spent DESC;""",
    ) == [
        {"category": "transport", "spent": 300000, "n": 2},
        {"category": "fees", "spent": 1075, "n": 1},
    ]
    assert (
        run_query(*statement, "SELECT * FROM transactions ORDER BY id LIMIT 1")[0]["id"]
        == 1
    )


def test_scope(statement):
    store, key = statement
    other = store.save(parse_csv(b"Date,Description,Amount\n01/01/2025,A,2"))
    query = "select count(*) as n from transactions"
    assert run_query(store, key, query) == [{"n": 6}]
    assert run_query(store, other, query) == [{"n": 1}]
    with pytest.raises(FileNotFoundError):
        run_query(store, uuid4(), query)
    with pytest.raises(ValueError, match="SQLite query failed"):
        run_query(store, key, "SELECT missing_column FROM transactions")


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "SELECT 1",
        "SELECT FROM",
        "DELETE FROM transactions",
        "DROP TABLE transactions",
        "UPDATE transactions SET amount_kobo=1",
        "PRAGMA table_info(transactions)",
        "SELECT * FROM transactions; SELECT * FROM transactions",
        "SELECT * FROM transactions; DELETE FROM transactions",
        "SELECT * FROM sqlite_master",
        "SELECT * FROM main.transactions",
        "SELECT * FROM transactions JOIN other ON 1=1",
        "SELECT * FROM transactions WHERE id IN (SELECT id FROM other)",
        "SELECT (SELECT COUNT(*) FROM transactions) FROM transactions",
        "SELECT * FROM transactions UNION SELECT * FROM other",
        "WITH transactions AS (SELECT * FROM other) SELECT * FROM transactions",
        "SELECT load_extension('bad') FROM transactions",
        "SELECT randomblob(1000000) FROM transactions",
        "SELECT * FROM transactions WHERE amount_kobo>1.5",
    ],
)
def test_reject_before_open(tmp_path, sql):
    with pytest.raises(ValueError):
        run_query(StatementStore(tmp_path), uuid4(), sql)


def test_engine_restrictions(statement):
    store, key = statement
    with closing(store.connect(key)) as db:
        db.set_authorizer(_authorise)
        for sql in [
            "SELECT * FROM sqlite_master",
            "DELETE FROM transactions",
            "SELECT random()",
            "PRAGMA database_list",
        ]:
            with pytest.raises(sqlite3.DatabaseError):
                db.execute(sql)
    assert len(store.read(key)) == 6


def test_result_limit(tmp_path):
    store = StatementStore(tmp_path)
    key = store.save(parse_csv(b"Date,Details,Amount\n" + b"01/01/2025,A,1\n" * 1001))
    with pytest.raises(ValueError, match="Too many"):
        run_query(store, key, "SELECT id FROM transactions")

import sqlite3
from contextlib import closing
from dataclasses import asdict
from uuid import uuid4

import pytest

from app.db.storage import StatementStore
from app.models.transactions import StoredTransaction
from app.services.ingest import parse_csv


def test_roundtrip(tmp_path):
    store = StatementStore(tmp_path)
    rows = parse_csv(
        "Date,Details,Amount,Balance\n01-Oct-2025 01:02:03,₦ test,-90071992547409.93,-1\n02/10/2025,B,2,".encode()
    )
    first = store.save(rows)
    second = store.save(rows[1:])
    expected = [
        StoredTransaction(**asdict(row), id=i, category="unknown")
        for i, row in enumerate(rows, 1)
    ]
    assert store.read(first) == expected
    assert StatementStore(tmp_path).read(first) == expected
    assert store.read(second) == [
        StoredTransaction(**asdict(rows[1]), id=1, category="unknown")
    ]

    ride = store.save(parse_csv(b"Date,Details,Amount\n01/10/2025,TRF BUS FARE,-1"))
    assert store.read(ride)[0].category == "transport"
    with (
        closing(store.connect(first)) as db,
        pytest.raises(sqlite3.OperationalError, match="readonly"),
    ):
        db.execute("DELETE FROM transactions")


def test_failed_import(tmp_path):
    store = StatementStore(tmp_path)
    rows = parse_csv(b"Date,Details,Amount\n01/10/2025,A,1")
    with pytest.raises(sqlite3.IntegrityError):
        store.save(rows + rows)
    with pytest.raises(ValueError):
        store.save([])
    with pytest.raises(FileNotFoundError):
        store.read(uuid4())
    assert not list(tmp_path.iterdir())

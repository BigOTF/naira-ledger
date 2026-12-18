"""Aggregate operational counters only. No statement, prompt, SQL or identity."""

import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import sqlalchemy as sa

from app.db.engine import postgres

ROOT = Path(__file__).resolve().parents[2] / ".private-reports"


def tracking():
    return bool(
        os.getenv("DATABASE_URL")
        and (os.getenv("LEDGER_PRODUCTION") == "1" or os.getenv("ADMIN_PASSWORD"))
    )


def count(event, outcome, started, tokens=None):
    if not tracking():
        return
    try:
        with postgres().begin() as db:
            db.execute(
                sa.text("""
                INSERT INTO activity(day,event,outcome,hits,elapsed,tokens,reported)
                VALUES (:day,:event,:outcome,1,:elapsed,:tokens,:reported)
                ON CONFLICT(day,event,outcome) DO UPDATE SET
                    hits=activity.hits+1, elapsed=activity.elapsed+excluded.elapsed,
                    tokens=activity.tokens+excluded.tokens, reported=activity.reported+excluded.reported
            """),
                {
                    "day": datetime.now(UTC).date().isoformat(),
                    "event": event,
                    "outcome": outcome,
                    "elapsed": round((perf_counter() - started) * 1000),
                    "tokens": tokens or 0,
                    "reported": int(tokens is not None),
                },
            )
    except sa.exc.SQLAlchemyError:
        # Monitoring must never block a successful upload or model response.
        return


def record(
    provider: str,
    status: str,
    started: float,
    reserved: int,
    cached: bool,
    retries: int,
):
    if os.getenv("LEDGER_METRICS") != "1":
        return
    elapsed = round((perf_counter() - started) * 1000)
    try:
        ROOT.mkdir(mode=0o700, exist_ok=True)
        with closing(sqlite3.connect(ROOT / "counts.db", timeout=0.25)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS counts(
                day TEXT, provider TEXT, status TEXT, requests INTEGER, latency INTEGER,
                reserved INTEGER, cached INTEGER, retries INTEGER, PRIMARY KEY(day,provider,status))""")
            db.execute(
                """INSERT INTO counts VALUES(?,?,?,1,?,?,?,?)
                ON CONFLICT(day,provider,status) DO UPDATE SET
                requests=requests+1,latency=latency+excluded.latency,reserved=reserved+excluded.reserved,
                cached=cached+excluded.cached,retries=retries+excluded.retries""",
                (
                    datetime.now(UTC).date().isoformat(),
                    provider,
                    status,
                    elapsed,
                    reserved,
                    int(cached),
                    retries,
                ),
            )
    except (OSError, sqlite3.Error):
        # Local reporting failures must never turn an answer into a failed request.
        return


def totals(root: Path):
    path = root / "counts.db"
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute("""SELECT day,provider,status,requests,latency/requests,
            reserved,cached,retries FROM counts ORDER BY day DESC,provider,status""").fetchall()

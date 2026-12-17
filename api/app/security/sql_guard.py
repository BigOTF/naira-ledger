import sqlite3
from contextlib import closing
from uuid import UUID

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from app.constants.limits import MAX_ROWS
from app.db.storage import StatementStore

_NODES = frozenset(
    [
        "select",
        "from",
        "table",
        "identifier",
        "column",
        "alias",
        "star",
        "literal",
        "null",
        "distinct",
        "where",
        "group",
        "having",
        "order",
        "ordered",
        "limit",
        "offset",
        "paren",
        "and",
        "or",
        "not",
        "eq",
        "neq",
        "lt",
        "lte",
        "gt",
        "gte",
        "between",
        "in",
        "is",
        "like",
        "neg",
        "add",
        "sub",
        "sum",
        "count",
        "min",
        "max",
        "substring",
        "lower",
        "upper",
        "case",
        "if",
        "coalesce",
    ]
)
_FUNCTIONS = {
    "sum",
    "count",
    "min",
    "max",
    "substring",
    "substr",
    "lower",
    "upper",
    "like",
    "coalesce",
}


def validate_sql(sql: str) -> str:
    """Render only the supported subset of SQLite SELECT syntax."""
    if not sql.strip() or len(sql) > 8192 or "\x00" in sql:
        raise ValueError("Invalid SQL length or content")
    try:
        statements = sqlglot.parse(sql, read="sqlite")
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            raise ValueError("Expected one SELECT")
        query = statements[0]
        tables = list(query.find_all(exp.Table))
        if (
            len(tables) != 1
            or not isinstance(tables[0].this, exp.Identifier)
            or tables[0].name.lower() != "transactions"
            or len(tables[0].parts) != 1
        ):
            raise ValueError("Expected only the transactions table")
        for node in query.walk():
            if node.key not in _NODES or (
                isinstance(node, exp.Select) and node is not query
            ):
                raise ValueError("Unsupported SQL expression")
            if isinstance(node, exp.Literal) and not node.is_string and not node.is_int:
                raise ValueError("Use integer kobo")
        return query.sql(
            dialect="sqlite",
            comments=False,
            identify=True,
            unsupported_level=sqlglot.ErrorLevel.RAISE,
        )
    except (SqlglotError, RecursionError) as error:
        raise ValueError("Invalid or unsupported SQL") from error


def _authorise(
    action: int,
    first: str | None,
    second: str | None,
    database: str | None,
    source: str | None,
) -> int:
    if source is not None:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if (
        action == sqlite3.SQLITE_READ
        and first == "transactions"
        and database in {"main", None}
    ):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and second in _FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_query(store: StatementStore, statement_id: UUID, sql: str) -> list[dict]:
    safe = validate_sql(sql)
    with closing(store.connect(statement_id)) as db:
        db.setconfig(sqlite3.SQLITE_DBCONFIG_DQS_DML, False)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.set_authorizer(_authorise)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 64)
        budget = iter(range(5000))
        db.set_progress_handler(lambda: int(next(budget, None) is None), 1000)
        try:
            cursor = db.execute(safe)
            names = [column[0].casefold() for column in cursor.description]
            if len(set(names)) != len(names):
                raise ValueError("Use unique output names")
            rows = cursor.fetchmany(MAX_ROWS + 1)
        except sqlite3.Error as error:
            raise ValueError(f"SQLite query failed: {error}") from error
        if len(rows) > MAX_ROWS:
            raise ValueError("Too many results, aggregate or limit to 1000 rows")
        return [dict(row) for row in rows]

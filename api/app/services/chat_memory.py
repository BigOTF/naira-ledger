"""Process-local question history and conservative free-tier reservations."""

from collections import Counter, OrderedDict
from datetime import UTC, datetime
from threading import Lock
from time import monotonic
from uuid import UUID

from langgraph.checkpoint.memory import InMemorySaver

from app.constants.limits import DAILY_TOKEN_BUDGET, MAX_QUESTIONS, SQL_OUTPUT_TOKENS
from app.llm import SYSTEM


class Session:
    def __init__(self, statement: UUID):
        self.config = {"configurable": {"thread_id": str(statement)}}
        self.lock = Lock()
        self.saver = InMemorySaver()
        self.updated = 0.0
        self.cached_sql: tuple[bytes, str] | None = None

    def context(self, question: str) -> list[str]:
        checkpoint = (
            self.saver.get(self.config) if monotonic() - self.updated < 1800 else None
        )
        prior = checkpoint["channel_values"]["questions"] if checkpoint else []
        if not checkpoint:
            self.cached_sql = None
        if prior and prior[-1] == question:
            return prior
        return [*prior, question][-MAX_QUESTIONS:]

    def replace(self, saver: InMemorySaver) -> None:
        # Discard the previous checkpoint chain, including questions outside the window.
        self.saver = saver
        self.updated = monotonic()


_sessions: OrderedDict[tuple[str, UUID], Session] = OrderedDict()
_lock = Lock()


def session_for(client: str, statement: UUID) -> Session:
    key = (client, statement)
    with _lock:
        if key not in _sessions:
            _sessions[key] = Session(statement)
        _sessions.move_to_end(key)
        if len(_sessions) > 128:
            _sessions.popitem(last=False)
        return _sessions[key]


def forget(statement: UUID) -> None:
    with _lock:
        for key in list(_sessions):
            if key[1] == statement:
                del _sessions[key]


class BudgetExceeded(Exception):
    pass


class DailyBudget:
    def __init__(self, limit: int = DAILY_TOKEN_BUDGET):
        self.limit = limit
        self.lock = Lock()
        self.day = datetime.now(UTC).date()
        self.used = Counter()

    def remaining(self, client: str) -> int:
        with self.lock:
            return (
                self.limit - self.used[client]
                if self.day == datetime.now(UTC).date()
                else self.limit
            )

    def reserve(self, client: str, prompt: str) -> int:
        # Count one unit per UTF-8 byte plus chat framing and the entire output cap.
        cost = len((SYSTEM + prompt).encode()) + 64 + SQL_OUTPUT_TOKENS
        with self.lock:
            today = datetime.now(UTC).date()
            if today != self.day:
                self.day = today
                self.used.clear()
            if self.used[client] + cost > self.limit:
                raise BudgetExceeded
            self.used[client] += cost
            return cost


budget = DailyBudget()

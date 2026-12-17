"""Process-local question history and conservative free-tier reservations."""

from collections import Counter
from datetime import UTC, datetime
from functools import lru_cache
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

    def context(self, question: str) -> list[str]:
        checkpoint = (
            self.saver.get(self.config) if monotonic() - self.updated < 1800 else None
        )
        prior = checkpoint["channel_values"]["questions"] if checkpoint else []
        return [*prior, question][-MAX_QUESTIONS:]

    def replace(self, saver: InMemorySaver) -> None:
        # Discard the previous checkpoint chain, including questions outside the window.
        self.saver = saver
        self.updated = monotonic()


@lru_cache(maxsize=128)
def session_for(client: str, statement: UUID) -> Session:
    return Session(statement)


class BudgetExceeded(Exception):
    pass


class DailyBudget:
    def __init__(self, limit: int = DAILY_TOKEN_BUDGET):
        self.limit = limit
        self.lock = Lock()
        self.day = datetime.now(UTC).date()
        self.used = Counter()

    def reserve(self, client: str, prompt: str) -> None:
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


budget = DailyBudget()

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, NamedTuple


class Amount(NamedTuple):
    amount_kobo: int
    direction: Literal["debit", "credit"]


@dataclass(frozen=True)
class Transaction:
    source_line: int
    date: datetime
    description: str
    amount_kobo: int
    direction: Literal["debit", "credit"]
    balance_kobo: int | None


@dataclass(frozen=True)
class StoredTransaction(Transaction):
    id: int
    category: str


@dataclass(frozen=True)
class Flag:
    transaction_id: int
    kind: str
    reason: str

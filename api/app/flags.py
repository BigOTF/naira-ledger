from collections import defaultdict
from dataclasses import dataclass

from app.storage import StoredTransaction

_FEE_LIMIT_KOBO = 50_000
_MIN_SAMPLE = 5


@dataclass(frozen=True)
class Flag:
    transaction_id: int
    kind: str
    reason: str


def find_flags(rows: list[StoredTransaction]) -> list[Flag]:
    groups = defaultdict(list)
    for row in rows:
        if row.direction == "debit" and row.category != "fees":
            groups[row.category].append(row.amount_kobo)
    twice_median = {}
    for category, amounts in groups.items():
        if len(amounts) >= _MIN_SAMPLE:
            amounts.sort()
            twice_median[category] = (
                amounts[(len(amounts) - 1) // 2] + amounts[len(amounts) // 2]
            )

    seen = {}
    flags = []
    for row in rows:
        key = (
            row.date,
            " ".join(row.description.casefold().split()),
            row.direction,
            row.amount_kobo,
        )
        first = seen.setdefault(key, row.id)
        if first != row.id:
            flags.append(
                Flag(
                    row.id,
                    "possible_duplicate",
                    f"Same recorded time, description, direction and amount as transaction {first}.",
                )
            )
        if row.direction != "debit":
            continue
        if row.category == "fees" and row.amount_kobo > _FEE_LIMIT_KOBO:
            flags.append(
                Flag(
                    row.id,
                    "unusual_fee",
                    f"Fee exceeds the review threshold of ₦{_FEE_LIMIT_KOBO // 100}.",
                )
            )
        median = twice_median.get(row.category)
        if median is not None and 2 * row.amount_kobo > 3 * median:
            flags.append(
                Flag(
                    row.id,
                    "spending_outlier",
                    f"More than three times the median debit for {row.category}.",
                )
            )
    return flags

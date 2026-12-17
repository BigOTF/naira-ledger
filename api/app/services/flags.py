import re
from collections import defaultdict, deque
from datetime import time, timedelta

from app.constants.limits import (
    BURST_COUNT,
    BURST_MINUTES,
    FEE_LIMIT_KOBO,
    MIN_SAMPLE,
    NEW_RECIPIENT_KOBO,
)
from app.models.transactions import Flag, StoredTransaction


def find_flags(rows: list[StoredTransaction]) -> list[Flag]:
    groups = defaultdict(list)
    for row in rows:
        if row.direction == "debit" and row.category != "fees":
            groups[row.category].append(row.amount_kobo)
    twice_median = {}
    for category, amounts in groups.items():
        if len(amounts) >= MIN_SAMPLE:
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
        if row.category == "fees" and row.amount_kobo > FEE_LIMIT_KOBO:
            flags.append(
                Flag(
                    row.id,
                    "unusual_fee",
                    f"Fee exceeds the review threshold of ₦{FEE_LIMIT_KOBO // 100}.",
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
    recent = deque()
    recipients = set()
    for row in sorted(rows, key=lambda r: (r.date, r.id)):
        if row.direction != "debit" or row.category != "transfer":
            continue
        match = re.search(r"\b(?:TO|TRF)\s+(.+)$", row.description, re.IGNORECASE)
        if match:
            name = " ".join(re.sub(r"\d+", "", match[1]).casefold().split())
            if (
                name
                and name not in recipients
                and row.amount_kobo >= NEW_RECIPIENT_KOBO
            ):
                flags.append(
                    Flag(
                        row.id,
                        "new_recipient",
                        f"First transfer to this recipient label in this statement is at least ₦{NEW_RECIPIENT_KOBO // 100:,}.",
                    )
                )
            recipients.add(name)
        if row.date.time() == time.min:
            continue
        if row.date.hour < 5:
            flags.append(
                Flag(
                    row.id,
                    "overnight_transfer",
                    "Transfer recorded before 05:00. Check the time shown by your bank.",
                )
            )
        while recent and row.date - recent[0] > timedelta(minutes=BURST_MINUTES):
            recent.popleft()
        recent.append(row.date)
        if len(recent) >= BURST_COUNT:
            flags.append(
                Flag(
                    row.id,
                    "rapid_transfers",
                    f"{len(recent)} outgoing transfers within {BURST_MINUTES} minutes.",
                )
            )
    return flags

from typing import NamedTuple


class Case(NamedTuple):
    fixture: str
    question: str
    expected: int


# Hand-calculated from the synthetic CSVs, in kobo for money.
CASES = [
    Case("split", "How much did I spend on transport in October?", 250000),
    Case("split", "What was my salary in September 2025?", 10000000),
    Case("split", "How many debit transactions were there?", 4),
    Case("split", "What did I spend in total?", 650075),
    Case("split", "How much was refunded?", 100000),
    Case("split", "What was my closing balance?", 9449925),
    Case("split", "How much did I spend on food?", 345075),
    Case("signed", "How much did I spend in October 2025?", 301075),
    Case("signed", "How much did I spend in November?", 800000),
    Case("signed", "How many transport payments did I make?", 2),
    Case("signed", "What was the biggest debit?", 800000),
    Case("signed", "How much was credited overall?", 5200000),
    Case("signed", "What did I pay in fees?", 1075),
    Case("signed", "How much did I spend on 2 October 2025?", 300000),
    Case("preamble", "How much did I spend on airtime and data combined?", 45000),
    Case("preamble", "How many credits did I receive?", 2),
    Case("preamble", "How much did I spend on food?", 100000),
    Case("preamble", "What was the smallest debit?", 2500),
    Case("preamble", "What was my final balance?", 2352500),
    Case("preamble", "What was my total spending?", 147500),
    Case("preamble", "How much came in by transfer excluding salary?", 500000),
]

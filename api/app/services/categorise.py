import re

# Payment channels are less informative than transaction purpose.
_RULES = (
    ("refund", r"refunds?|reversals?"),
    ("fees", r"fees?|charges?|stamp duty|sms alert|account maintenance"),
    ("salary", r"salary|payroll"),
    ("airtime_data", r"airtime|data (?:bundle|plan|subscription)|mobile data"),
    ("transport", r"uber|bolt|ride|bus fare|taxi|brt"),
    ("food", r"cafe|restaurant|groceries|supermarket|mart|eatery"),
    ("health", r"pharmacy|hospital|clinic"),
    ("food", r"chowdeck|chicken republic|shoprite|kilimanjaro|foodco"),
    ("subscription", r"netflix|spotify|showmax|dstv|gotv"),
    ("utilities", r"electricity|ikedc|ekedc|aedc|water bill"),
    ("withdrawal", r"atm|cash withdrawal"),
    ("transfer", r"nip|trf|transfers?|outward to|inward from"),
)

CATEGORIES = {key for key, _ in _RULES} | {"unknown", "shopping", "rent", "education"}


def categorise(description: str) -> str:
    words = re.sub(r"[\W_]+", " ", description.casefold())
    for category, pattern in _RULES:
        if re.search(rf"\b(?:{pattern})\b", words):
            return category
    return "unknown"

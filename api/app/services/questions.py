import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.db.storage import StatementStore
from app.llm import Generator
from app.schemas.questions import Answer, Question
from app.security.sql_guard import run_query


class _State(TypedDict):
    sql: str
    error: str
    attempts: int
    rows: list[dict]


_MONTH = re.compile(
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b",
    re.IGNORECASE,
)


def _format(key: str, value: object) -> str:
    if isinstance(value, int) and "kobo" in key.lower():
        naira, kobo = divmod(abs(value), 100)
        return f"{'-' if value < 0 else ''}₦{naira:,}.{kobo:02}"
    return str(value)


def _answer(rows: list[dict]) -> str:
    if not rows or all(v is None for row in rows for v in row.values()):
        return "No matching transactions."
    return "\n".join(
        ", ".join(
            f"{k.replace('_kobo', '').replace('_', ' ')}: {_format(k, v)}"
            for k, v in row.items()
        )
        for row in rows[:10]
    )


def ask(store: StatementStore, request: Question, generate: Generator) -> Answer:
    key = request.statement_id
    bounds = run_query(
        store, key, "SELECT MIN(date) AS first, MAX(date) AS last FROM transactions"
    )[0]
    first, last = bounds["first"], bounds["last"]
    question = request.question
    if (
        first[:4] != last[:4]
        and _MONTH.search(question)
        and not re.search(r"\b[0-9]{4}\b", question)
    ):
        return Answer(status="clarify", answer="Which year do you mean?")
    prompt = f"""SQLite table transactions(id, source_line, date, description, amount_kobo, direction, balance_kobo, category).
Dates are ISO local text from {first} through {last}. Use inclusive start and exclusive end dates.
Amounts are positive integer kobo. Spending means direction='debit', income means direction='credit'.
Categories: transport, food, fees, salary, airtime_data, transfer, refund, health, unknown.
Use one SELECT directly from transactions. No joins, CTEs, subqueries or date functions.
Use SUM, COUNT, MIN, MAX or simple columns. Alias monetary results with suffix _kobo.
Return only requested columns. Question: {question}"""

    def propose(state: _State) -> dict:
        feedback = ""
        if state["error"]:
            feedback = f"\nPrevious SQL: {state['sql'][:8192]}\nError: {state['error'][:500]}\nCorrect the query."
        return {"sql": generate(prompt + feedback), "attempts": state["attempts"] + 1}

    def execute(state: _State) -> dict:
        try:
            rows = run_query(store, key, state["sql"])
        except ValueError as error:
            return {"error": str(error)}
        return {"rows": rows, "error": ""}

    graph = StateGraph(_State)
    graph.add_node("propose", propose)
    graph.add_node("execute", execute)
    graph.add_edge(START, "propose")
    graph.add_edge("propose", "execute")
    graph.add_conditional_edges(
        "execute", lambda s: "propose" if s["error"] and s["attempts"] < 4 else END
    )
    result = graph.compile().invoke({"sql": "", "error": "", "rows": [], "attempts": 0})
    retries = result["attempts"] - 1
    if result["error"]:
        return Answer(
            status="failed",
            answer="I couldn't run a valid query. Try rephrasing.",
            retries=retries,
        )
    rows = result["rows"]
    return Answer(status="answered", answer=_answer(rows), rows=rows, retries=retries)

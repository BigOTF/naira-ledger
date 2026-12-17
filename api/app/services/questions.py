import re
from typing import Annotated, TypedDict

from langgraph.channels import UntrackedValue
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.db.storage import StatementStore
from app.llm import Generator
from app.schemas.questions import Answer, Question
from app.security.sql_guard import run_query
from app.services.answers import format_answer
from app.services.chat_memory import Session


class _State(TypedDict):
    questions: list[str]
    sql: Annotated[str, UntrackedValue]
    error: Annotated[str, UntrackedValue]
    attempts: Annotated[int, UntrackedValue]
    rows: Annotated[list[dict], UntrackedValue]


_MONTH = re.compile(
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b",
    re.IGNORECASE,
)


def ask(
    store: StatementStore,
    request: Question,
    generate: Generator,
    session: Session | None = None,
) -> Answer:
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
For a person's name match description LIKE '%name%'. For payment details select date, description, direction, amount_kobo, balance_kobo and category.
Return only requested columns. Earlier questions are context for follow-ups only."""

    def propose(state: _State) -> dict:
        feedback = ""
        if state["error"]:
            feedback = f"\nPrevious SQL: {state['sql'][:600]}\nError: {state['error'][:180]}\nCorrect the query."
        history = "".join(f"\nEarlier question: {q}" for q in state["questions"][:-1])
        return {
            "sql": generate(f"{prompt}{history}\nQuestion: {question}{feedback}"),
            "attempts": state["attempts"] + 1,
        }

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
    saver = InMemorySaver() if session else None
    initial: _State = {
        "questions": session.context(question) if session else [question],
        "sql": "",
        "error": "",
        "rows": [],
        "attempts": 0,
    }
    result = graph.compile(checkpointer=saver).invoke(
        initial,
        config=session.config if session else None,
        durability="exit" if session else None,
    )
    retries = result["attempts"] - 1
    if result["error"]:
        return Answer(
            status="failed",
            answer="I couldn't run a valid query. Try rephrasing.",
            retries=retries,
        )
    if session and saver is not None:
        session.replace(saver)
    rows = result["rows"]
    return Answer(
        status="answered", answer=format_answer(rows), rows=rows, retries=retries
    )

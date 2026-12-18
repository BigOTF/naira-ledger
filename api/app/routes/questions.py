import os
from hashlib import sha256
from time import perf_counter

from fastapi import APIRouter, HTTPException, Request

from app import llm
from app.routes.dependencies import Store
from app.schemas.questions import Answer, Question, Usage
from app.services.chat_memory import BudgetExceeded, budget, session_for
from app.services.metrics import count, record, tracking
from app.services.questions import ask

router = APIRouter()

_PRESETS = {
    "how much did i spend on transport?": "SELECT COALESCE(SUM(amount_kobo),0) AS transport_kobo FROM transactions WHERE direction='debit' AND category='transport'",
    "how much did i pay in fees?": "SELECT COALESCE(SUM(amount_kobo),0) AS fees_kobo FROM transactions WHERE direction='debit' AND category='fees'",
    "what was my largest debit?": "SELECT * FROM transactions WHERE direction='debit' ORDER BY amount_kobo DESC,id LIMIT 1",
    "chart my spending by category": "SELECT category, SUM(amount_kobo) AS total_kobo FROM transactions WHERE direction='debit' GROUP BY category ORDER BY total_kobo DESC",
}


@router.post("/ask")
def ask_question(request: Question, store: Store, http: Request) -> Answer:
    started = perf_counter()
    outcome = "error"
    retries = 0
    client = http.client.host if http.client else "local"
    session = session_for(client, request.statement_id)

    primary = os.getenv("LLM_PROVIDER") or (
        "google"
        if os.getenv("GOOGLE_API_KEY") and not os.getenv("GROQ_API_KEY")
        else "groq"
    )
    demo = os.getenv("LEDGER_DEMO") == "1"
    fallback = os.getenv("LLM_FALLBACK_PROVIDER", "")
    usage = Usage(limit=budget.limit)
    initial = None
    candidate = ""
    provider = primary

    def call(prompt: str) -> str:
        usage.reserved += budget.reserve(client, prompt)
        usage.providers.append(provider)
        if tracking():
            begin = perf_counter()
            reported = []
            try:
                sql = llm.generate_sql(
                    prompt, provider=provider, observe=reported.append
                )
            except llm.ModelUnavailable:
                count(
                    provider if provider in ("google", "groq") else "unknown",
                    "failed",
                    begin,
                )
                raise
            count(provider, "ok", begin, reported[0] if reported else None)
            return sql
        if provider == primary:
            if os.getenv("LLM_PROVIDER") or provider == "groq":
                return llm.generate_sql(prompt)
            return llm.generate_sql(prompt, provider=provider)
        return llm.generate_sql(prompt, provider=provider)

    def generate(prompt: str) -> str:
        nonlocal initial, candidate, provider
        if initial is None:
            initial = sha256(f"{primary}|{fallback}|{prompt}".encode()).digest()
            if session.cached_sql and session.cached_sql[0] == initial:
                usage.cached = True
                candidate = session.cached_sql[1]
                return candidate
        try:
            candidate = call(prompt)
        except llm.ModelUnavailable:
            if fallback not in ("google", "groq") or provider == fallback:
                raise
            provider = fallback
            candidate = call(prompt)
        return candidate

    try:
        with session.lock:
            if demo:
                preset = _PRESETS.get(request.question.casefold())
                if preset:
                    result = ask(store, request, lambda _: preset)
                    outcome = result.status
                    return result
                if not os.getenv(primary.upper() + "_API_KEY", "").strip():
                    raise HTTPException(
                        422,
                        "Free-form AI chat is off in this demo. Choose a suggested question.",
                    )
            result = ask(store, request, generate, session)
            if result.status == "answered" and initial is not None:
                session.cached_sql = (initial, candidate)
            usage.remaining = budget.remaining(client)
            result.usage = usage
            outcome = result.status
            retries = result.retries
            return result
    except BudgetExceeded:
        outcome = "budget"
        raise HTTPException(
            429, "Daily chat budget reached. Try again after midnight UTC."
        ) from None
    except FileNotFoundError:
        raise HTTPException(404, "Statement not found") from None
    except llm.ModelUnavailable as error:
        outcome = "unavailable"
        raise HTTPException(503, str(error)) from None
    finally:
        route = " → ".join(
            dict.fromkeys(p for p in usage.providers if p in {"google", "groq"})
        )
        http.state.chat_outcome = outcome
        record(
            route or "local", outcome, started, usage.reserved, usage.cached, retries
        )

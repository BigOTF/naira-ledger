import os
from hashlib import sha256
from time import perf_counter

from fastapi import APIRouter, HTTPException, Request

from app import llm
from app.routes.dependencies import Store
from app.schemas.questions import Answer, Question, Usage
from app.services.chat_memory import BudgetExceeded, budget, session_for
from app.services.metrics import record
from app.services.questions import ask

router = APIRouter()


@router.post("/ask")
def ask_question(request: Question, store: Store, http: Request) -> Answer:
    started = perf_counter()
    outcome = "error"
    retries = 0
    client = http.client.host if http.client else "local"
    session = session_for(client, request.statement_id)

    primary = os.getenv("LLM_PROVIDER", "groq")
    fallback = os.getenv("LLM_FALLBACK_PROVIDER", "")
    usage = Usage(limit=budget.limit)
    initial = None
    candidate = ""
    provider = primary

    def call(prompt: str) -> str:
        usage.reserved += budget.reserve(client, prompt)
        usage.providers.append(provider)
        if provider == primary:
            return llm.generate_sql(prompt)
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
        record(
            route or "local", outcome, started, usage.reserved, usage.cached, retries
        )

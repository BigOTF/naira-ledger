from fastapi import APIRouter, HTTPException, Request

from app import llm
from app.routes.dependencies import Store
from app.schemas.questions import Answer, Question
from app.services.chat_memory import BudgetExceeded, budget, session_for
from app.services.questions import ask

router = APIRouter()


@router.post("/ask")
def ask_question(request: Question, store: Store, http: Request) -> Answer:
    client = http.client.host if http.client else "local"
    session = session_for(client, request.statement_id)

    def generate(prompt: str) -> str:
        budget.reserve(client, prompt)
        return llm.generate_sql(prompt)

    try:
        with session.lock:
            return ask(store, request, generate, session)
    except BudgetExceeded:
        raise HTTPException(
            429, "Daily chat budget reached. Try again after midnight UTC."
        ) from None
    except FileNotFoundError:
        raise HTTPException(404, "Statement not found") from None
    except llm.ModelUnavailable as error:
        raise HTTPException(503, str(error)) from None

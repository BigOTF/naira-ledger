from fastapi import APIRouter, HTTPException

from app import llm
from app.routes.dependencies import Store
from app.schemas.questions import Answer, Question
from app.services.questions import ask

router = APIRouter()


@router.post("/ask")
def ask_question(request: Question, store: Store) -> Answer:
    try:
        return ask(store, request, llm.generate_sql)
    except FileNotFoundError:
        raise HTTPException(404, "Statement not found") from None
    except llm.ModelUnavailable as error:
        raise HTTPException(503, str(error)) from None

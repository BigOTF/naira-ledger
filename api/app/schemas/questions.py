from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.constants.limits import QUESTION_CHARS


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    statement_id: UUID
    question: str = Field(min_length=1, max_length=QUESTION_CHARS)


class Answer(BaseModel):
    status: Literal["answered", "clarify", "failed"]
    answer: str
    rows: list[dict] = Field(default_factory=list)
    retries: int = 0
    chart: list[tuple[str, str]] = Field(default_factory=list)

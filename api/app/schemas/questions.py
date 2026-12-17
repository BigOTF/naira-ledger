from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    statement_id: UUID
    question: str = Field(min_length=1, max_length=1000)


class Answer(BaseModel):
    status: Literal["answered", "clarify", "failed"]
    answer: str
    rows: list[dict] = Field(default_factory=list)
    retries: int = 0

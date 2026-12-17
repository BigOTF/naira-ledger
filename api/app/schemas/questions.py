from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.constants.limits import QUESTION_CHARS


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    statement_id: UUID
    question: str = Field(min_length=1, max_length=QUESTION_CHARS)


class Usage(BaseModel):
    limit: int = 0
    providers: list[str] = Field(default_factory=list)
    cached: bool = False
    reserved: int = 0
    remaining: int = 0


class Answer(BaseModel):
    usage: Usage | None = None
    status: Literal["answered", "clarify", "failed"]
    answer: str
    rows: list[dict] = Field(default_factory=list)
    retries: int = 0
    chart: list[tuple[str, str]] = Field(default_factory=list)

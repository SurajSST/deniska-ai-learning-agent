from typing import Literal

from pydantic import BaseModel, Field

Track = Literal["CDC_CORE", "MBBS_ENTRANCE", "GENETICS_ENRICHMENT", "GENERAL_ENRICHMENT"]


class ChatRequest(BaseModel):
    student_id: str = Field(default="local-demo-student", min_length=1)
    grade: Literal[11, 12] = 11
    subject: str | None = None
    track: Track = "CDC_CORE"
    language: Literal["en", "ne", "mixed"] = "mixed"
    message: str = Field(min_length=1, max_length=8000)


class ChatResponse(BaseModel):
    answer: str
    mode: Literal["explain", "hint", "quiz", "plan", "redirect"] = "explain"
    sources: list[str] = Field(default_factory=list)
    next_question: str | None = None
    curriculum_verified: bool = False

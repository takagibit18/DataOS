from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, Field

from app.domain.contracts import Citation, RetrievedChunk


class GeneratedAnswer(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    confidence: float = Field(default=0, ge=0, le=1)
    warnings: list[str] = Field(default_factory=list)
    no_answer_reason: str | None = None


class AnswerGenerator(Protocol):
    def generate(
        self,
        question: str,
        hits: Sequence[RetrievedChunk],
    ) -> GeneratedAnswer:
        """Generate an evidence-grounded answer or an explicit refusal."""

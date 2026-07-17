from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class RagQueryRequest(QueryRequest):
    filters: dict[str, Any] = Field(default_factory=dict)
    strategy: Literal["bm25", "vector", "hybrid"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=50)


class EvaluationRunRequest(BaseModel):
    strategy: Literal["bm25", "hybrid"] = "hybrid"


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any
    trace_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody

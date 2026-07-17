from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class QueryMode(StrEnum):
    STRUCTURED = "STRUCTURED"
    UNSTRUCTURED = "UNSTRUCTURED"
    HYBRID = "HYBRID"
    CLARIFICATION = "CLARIFICATION"
    NO_ANSWER = "NO_ANSWER"


class ParseQuality(StrEnum):
    HIGH = "HIGH"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"


class Aggregation(StrEnum):
    COUNT = "COUNT"
    SUM = "SUM"
    AVG = "AVG"
    MIN = "MIN"
    MAX = "MAX"


class SortDirection(StrEnum):
    ASC = "ASC"
    DESC = "DESC"


class TimeRange(BaseModel):
    start: date
    end: date


class QueryFilter(BaseModel):
    field: str
    operator: str = "eq"
    value: str | int | float | list[str]


class OrderBy(BaseModel):
    field: str
    direction: SortDirection = SortDirection.DESC


class SemanticQueryPlan(BaseModel):
    metric: str
    aggregation: Aggregation
    dimensions: list[str] = Field(default_factory=list)
    filters: list[QueryFilter] = Field(default_factory=list)
    time_range: TimeRange | None = None
    order_by: OrderBy | None = None
    limit: int = Field(default=100, ge=1, le=1000)
    rationale: list[str] = Field(default_factory=list)


class ExtractedChunk(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    text: str
    title: str | None = None
    section_path: list[str] = Field(default_factory=list)
    table_content: list[list[str]] = Field(default_factory=list)
    page_number: int | None = Field(default=None, ge=1)
    sheet_name: str | None = None
    source_location: str
    supplier_name: str | None = None
    product_name: str | None = None
    document_type: str | None = None
    document_version: str | None = None
    data_time: datetime | None = None
    ingestion_id: str
    chunk_id: str
    access_tags: list[str] = Field(default_factory=list)
    checksum: str
    parse_quality: ParseQuality = ParseQuality.HIGH


class ExtractedDocument(BaseModel):
    file_name: str
    file_type: str
    title: str | None = None
    checksum: str
    ingestion_id: str
    chunks: list[ExtractedChunk] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class Citation(BaseModel):
    chunk_id: str
    document_id: str
    file_name: str
    source_location: str
    quote: str
    supplier_id: str | None = None
    product_id: str | None = None
    page_number: int | None = None
    section: str | None = None


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    text: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)
    score_breakdown: dict[str, float] = Field(default_factory=dict)


class StructuredResult(BaseModel):
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    summary: str = ""
    execution_ms: float = 0.0


class LatencyBreakdown(BaseModel):
    total_ms: float = 0.0
    stages: dict[str, float] = Field(default_factory=dict)


class QueryResponse(BaseModel):
    answer: str
    query_mode: QueryMode
    confidence: float = Field(ge=0, le=1)
    structured_result: StructuredResult | None = None
    semantic_query_plan: SemanticQueryPlan | None = None
    generated_sql: str | None = None
    sql_parameters: dict[str, Any] = Field(default_factory=dict)
    citations: list[Citation] = Field(default_factory=list)
    retrieved_chunks: list[RetrievedChunk] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    no_answer_reason: str | None = None
    trace_id: str = Field(default_factory=lambda: uuid4().hex)
    latency: LatencyBreakdown = Field(default_factory=LatencyBreakdown)

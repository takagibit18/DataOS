from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy import text

from app.core.config import AppMode, Settings
from app.core.database import Database
from app.domain.contracts import (
    ExtractedChunk,
    LatencyBreakdown,
    ParseQuality,
    QueryMode,
    QueryResponse,
    SemanticQueryPlan,
    TimeRange,
)


def test_query_response_exposes_traceable_defaults() -> None:
    response = QueryResponse(
        answer="证据不足",
        query_mode=QueryMode.NO_ANSWER,
        confidence=0.0,
    )

    payload = response.model_dump(mode="json")
    assert payload["citations"] == []
    assert payload["retrieved_chunks"] == []
    assert payload["warnings"] == []
    assert payload["trace_id"]
    assert payload["latency"]["total_ms"] == 0.0


def test_query_response_list_defaults_are_not_shared() -> None:
    first = QueryResponse(answer="a", query_mode=QueryMode.STRUCTURED, confidence=1)
    second = QueryResponse(answer="b", query_mode=QueryMode.UNSTRUCTURED, confidence=0.5)

    first.warnings.append("isolated")

    assert second.warnings == []


def test_confidence_is_bounded() -> None:
    with pytest.raises(ValidationError):
        QueryResponse(answer="invalid", query_mode=QueryMode.NO_ANSWER, confidence=1.1)


def test_semantic_query_plan_carries_time_and_limit() -> None:
    plan = SemanticQueryPlan(
        metric="overall_score",
        aggregation="AVG",
        dimensions=["supplier"],
        time_range=TimeRange(start=date(2026, 1, 1), end=date(2026, 6, 30)),
        limit=3,
    )

    assert plan.time_range is not None
    assert plan.time_range.start == date(2026, 1, 1)
    assert plan.limit == 3


def test_extracted_chunk_requires_lineage_and_quality() -> None:
    chunk = ExtractedChunk(
        text="兼容性测试通过 18 项，仍存在旧版驱动风险。",
        source_location="page:2",
        ingestion_id="ing-001",
        chunk_id="chunk-001",
        checksum="abc123",
        parse_quality=ParseQuality.DEGRADED,
        access_tags=["procurement"],
    )

    assert chunk.source_location == "page:2"
    assert chunk.parse_quality is ParseQuality.DEGRADED
    assert chunk.access_tags == ["procurement"]


def test_latency_total_defaults_to_zero() -> None:
    assert LatencyBreakdown().total_ms == 0


def test_settings_default_to_offline_local_mode(tmp_path) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        artifact_dir=tmp_path / "artifacts",
        database_url=f"sqlite+pysqlite:///{tmp_path / 'dataos.db'}",
    )

    assert settings.mode is AppMode.LOCAL
    assert settings.max_upload_bytes == 20 * 1024 * 1024
    assert settings.retrieval_top_k == 5
    assert settings.random_seed == 20260715


def test_database_session_commits_and_closes() -> None:
    database = Database("sqlite+pysqlite:///:memory:")

    with database.session() as session:
        assert session.scalar(text("SELECT 1")) == 1

    database.dispose()

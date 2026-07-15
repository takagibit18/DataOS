from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.domain.contracts import QueryMode, RetrievedChunk
from app.domain.models import Base
from app.generation.extractive import ExtractiveAnswerGenerator
from app.normalization.rules import RuleCatalog
from app.normalization.service import Normalizer
from app.orchestration.router import QueryRouter
from app.orchestration.service import QueryOrchestrator
from app.retrieval.rerank import DeterministicReranker
from app.retrieval.service import HybridRetriever
from app.semantic_layer.catalog import SemanticCatalog
from app.storage.seed import seed_business_data
from app.structured_query.compiler import SafeSQLCompiler
from app.structured_query.executor import ReadOnlyExecutor
from app.structured_query.parser import LocalSemanticParser

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def evidence() -> list[RetrievedChunk]:
    common = {
        "document_type": "test_report",
        "source_location": "section:测试结论",
        "access_tags": ["procurement"],
    }
    return [
        RetrievedChunk(
            chunk_id="chunk-stellar-strength",
            document_id="doc-stellar-manual",
            text="星海数科的独特优势是批量语义治理、字段级血缘和统一元数据检索。",
            score=0,
            metadata={
                **common,
                "file_name": "stellar-product-manual.md",
                "supplier_id": "supplier-stellar",
                "supplier_name": "星海数据科技有限公司",
                "title": "产品独特优势",
            },
        ),
        RetrievedChunk(
            chunk_id="chunk-stellar-risk",
            document_id="doc-stellar-test",
            text="测试报告显示星海数科的旧版驱动存在兼容性风险，可能影响交付。",
            score=0,
            metadata={
                **common,
                "file_name": "stellar-test-report.md",
                "supplier_id": "supplier-stellar",
                "supplier_name": "星海数据科技有限公司",
                "title": "兼容性与交付风险",
            },
        ),
        RetrievedChunk(
            chunk_id="chunk-cloudridge-risk",
            document_id="doc-cloudridge-test",
            text="测试报告显示云岚智算存在跨区域网络抖动，可能造成交付延期风险。",
            score=0,
            metadata={
                **common,
                "file_name": "cloudridge-test-report.md",
                "supplier_id": "supplier-cloudridge",
                "supplier_name": "云岚智算有限公司",
                "title": "交付风险与整改",
            },
        ),
    ]


@pytest.fixture
def orchestrator(evidence: list[RetrievedChunk]):
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        seed_business_data(session)
    catalog = SemanticCatalog.from_yaml(ROOT / "configs" / "semantic_layer.yml")
    normalizer = Normalizer(RuleCatalog.from_yaml(ROOT / "configs" / "normalization.yml"))
    service = QueryOrchestrator(
        router=QueryRouter(),
        parser=LocalSemanticParser(catalog, normalizer),
        compiler=SafeSQLCompiler(catalog),
        executor=ReadOnlyExecutor(engine),
        retriever=HybridRetriever(
            evidence,
            vector_dimensions=128,
            min_score=0.05,
            reranker=DeterministicReranker(),
        ),
        generator=ExtractiveAnswerGenerator(),
        semantic_catalog=catalog,
    )
    yield service
    engine.dispose()


def test_structured_query_preserves_plan_sql_and_result(
    orchestrator: QueryOrchestrator,
) -> None:
    response = orchestrator.query("哪个部门的合同总金额最高？")

    assert response.query_mode is QueryMode.STRUCTURED
    assert response.structured_result is not None
    assert response.structured_result.rows[0]["department_id"] == "dept-tech"
    assert response.semantic_query_plan is not None
    assert response.generated_sql is not None
    assert response.sql_parameters["limit"] == 1
    assert "74000000" in response.answer
    assert response.citations == []


def test_unstructured_query_returns_grounded_citation(
    orchestrator: QueryOrchestrator,
) -> None:
    response = orchestrator.query("星海数科产品有什么独特优势？")

    assert response.query_mode is QueryMode.UNSTRUCTURED
    assert "字段级血缘" in response.answer
    assert [citation.chunk_id for citation in response.citations] == [
        "chunk-stellar-strength"
    ]
    assert response.retrieved_chunks


def test_hybrid_query_uses_structured_entity_to_filter_documents(
    orchestrator: QueryOrchestrator,
) -> None:
    response = orchestrator.query("合同金额最高的供应商在测试报告中有哪些交付风险？")

    assert response.query_mode is QueryMode.HYBRID
    assert response.structured_result is not None
    assert response.structured_result.rows
    assert response.citations
    supplier_id = response.structured_result.rows[0]["supplier_id"]
    assert supplier_id == "supplier-cloudridge"
    assert {citation.supplier_id for citation in response.citations} == {supplier_id}
    assert all(
        hit.metadata["supplier_id"] == supplier_id for hit in response.retrieved_chunks
    )


def test_ambiguous_metric_returns_clarification(orchestrator: QueryOrchestrator) -> None:
    response = orchestrator.query("各供应商表现怎么样？")

    assert response.query_mode is QueryMode.CLARIFICATION
    assert response.no_answer_reason
    assert "指标" in response.answer


def test_missing_evidence_returns_no_answer(orchestrator: QueryOrchestrator) -> None:
    response = orchestrator.query("火星量子传送门专利编号是什么？")

    assert response.query_mode is QueryMode.NO_ANSWER
    assert response.citations == []
    assert response.no_answer_reason


def test_response_has_trace_and_stage_latency(orchestrator: QueryOrchestrator) -> None:
    response = orchestrator.query("各供应商平均技术评分是多少？")

    assert len(response.trace_id) == 32
    assert response.latency.total_ms >= 0
    assert {"route", "semantic_parse", "sql_compile", "sql_execute"} <= set(
        response.latency.stages
    )

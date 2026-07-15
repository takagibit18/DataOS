from __future__ import annotations

from collections.abc import Sequence

import pytest

from app.domain.contracts import RetrievedChunk
from app.retrieval.bm25 import BM25Index
from app.retrieval.fusion import RankedItem, rrf_fuse
from app.retrieval.rerank import DeterministicReranker
from app.retrieval.service import HybridRetriever, MetadataFilter
from app.retrieval.tokenize import tokenize
from app.retrieval.vector import HashVectorIndex


@pytest.fixture(scope="module")
def chunks() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk_id="chunk-stellar-test-v2-risk",
            document_id="doc-stellar-test-v2",
            text="星海数科第二版测试报告指出，旧版驱动存在兼容性风险，交付前需要完成适配。",
            score=0,
            metadata={
                "supplier_id": "supplier-stellar",
                "title": "测试报告 v2 风险与整改",
                "document_type": "test_report",
                "version": "2.0",
                "access_tags": ["procurement", "risk"],
            },
        ),
        RetrievedChunk(
            chunk_id="chunk-stellar-strength",
            document_id="doc-stellar-product",
            text="星海数科平台支持批量治理、字段级血缘和统一元数据检索。",
            score=0,
            metadata={
                "supplier_id": "supplier-stellar",
                "title": "产品能力与独特优势",
                "document_type": "product_manual",
                "version": "1.0",
                "access_tags": ["procurement"],
            },
        ),
        RetrievedChunk(
            chunk_id="chunk-stellar-payment",
            document_id="doc-stellar-contract",
            text="星海数科合同采用五成首付款、三成阶段款和两成验收尾款。",
            score=0,
            metadata={
                "supplier_id": "supplier-stellar",
                "title": "合同付款条款",
                "document_type": "contract",
                "version": "1.0",
                "access_tags": ["finance"],
            },
        ),
        RetrievedChunk(
            chunk_id="chunk-cloudridge-risk",
            document_id="doc-cloudridge-test",
            text="云岚智算测试发现跨区域网络抖动风险，需要优化链路。",
            score=0,
            metadata={
                "supplier_id": "supplier-cloudridge",
                "title": "云服务测试风险",
                "document_type": "test_report",
                "version": "1.0",
                "access_tags": ["risk"],
            },
        ),
    ]


def _ids(items: Sequence[RankedItem]) -> list[str]:
    return [item.chunk_id for item in items]


def test_tokenizer_uses_chinese_bigrams_and_english_number_tokens() -> None:
    tokens = tokenize("兼容性风险 API v2")

    assert {"兼容", "容性", "性风", "风险", "api", "v2"} <= set(tokens)


def test_bm25_promotes_exact_risk_evidence(chunks: list[RetrievedChunk]) -> None:
    ranking = BM25Index(chunks).search("兼容性风险", top_k=3)

    assert ranking[0].chunk_id == "chunk-stellar-test-v2-risk"
    assert ranking[0].score > 0


def test_hash_vector_index_is_deterministic(chunks: list[RetrievedChunk]) -> None:
    first = HashVectorIndex(chunks, dimensions=128).search("字段级血缘", top_k=2)
    second = HashVectorIndex(chunks, dimensions=128).search("字段级血缘", top_k=2)

    assert first == second
    assert first[0].chunk_id == "chunk-stellar-strength"


def test_rrf_fusion_rewards_items_present_in_both_rankings() -> None:
    first = [RankedItem("a", 3), RankedItem("b", 2)]
    second = [RankedItem("b", 8), RankedItem("c", 4)]

    fused = rrf_fuse([first, second], k=60)

    assert _ids(fused) == ["b", "a", "c"]
    assert fused[0].score == pytest.approx(1 / 62 + 1 / 61)


def test_metadata_filter_handles_scalar_and_collection_fields(
    chunks: list[RetrievedChunk],
) -> None:
    metadata_filter = MetadataFilter(
        {"supplier_id": "supplier-stellar", "access_tags": "risk"}
    )

    assert metadata_filter.matches(chunks[0])
    assert not metadata_filter.matches(chunks[1])
    assert not metadata_filter.matches(chunks[3])


@pytest.fixture(scope="module")
def retriever(chunks: list[RetrievedChunk]) -> HybridRetriever:
    return HybridRetriever(
        chunks,
        vector_dimensions=128,
        candidate_pool=10,
        min_score=0.05,
        reranker=DeterministicReranker(),
    )


def test_hybrid_retrieval_filters_supplier_and_promotes_risk(
    retriever: HybridRetriever,
) -> None:
    hits = retriever.search(
        "兼容性风险",
        {"supplier_id": "supplier-stellar"},
        "hybrid",
        3,
    )

    assert hits[0].chunk_id == "chunk-stellar-test-v2-risk"
    assert all(hit.metadata["supplier_id"] == "supplier-stellar" for hit in hits)
    assert hits[0].score_breakdown["rerank"] > 0
    assert {"bm25", "vector", "rrf", "rerank", "final"} <= set(
        hits[0].score_breakdown
    )


@pytest.mark.parametrize("strategy", ["bm25", "vector", "hybrid"])
def test_all_retrieval_strategies_return_explainable_scores(
    retriever: HybridRetriever,
    strategy: str,
) -> None:
    hits = retriever.search("合同付款条款", None, strategy, 2)

    assert hits
    assert hits[0].chunk_id == "chunk-stellar-payment"
    assert hits[0].score == hits[0].score_breakdown["final"]


def test_metadata_filter_is_applied_before_top_k(retriever: HybridRetriever) -> None:
    hits = retriever.search(
        "风险",
        {"supplier_id": "supplier-cloudridge"},
        "hybrid",
        1,
    )

    assert [hit.chunk_id for hit in hits] == ["chunk-cloudridge-risk"]


def test_irrelevant_question_returns_no_hits(retriever: HybridRetriever) -> None:
    assert retriever.search("火星量子传送门专利编号", None, "hybrid", 3) == []


def test_entity_overlap_alone_cannot_satisfy_missing_topic(
    retriever: HybridRetriever,
) -> None:
    hits = retriever.search(
        "星海数科是否获得火星量子传送专利？",
        {"supplier_id": "supplier-stellar"},
        "hybrid",
        3,
    )

    assert hits == []


def test_invalid_strategy_fails_closed(retriever: HybridRetriever) -> None:
    with pytest.raises(ValueError, match="strategy"):
        retriever.search("风险", None, "magic", 3)

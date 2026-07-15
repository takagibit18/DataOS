from __future__ import annotations

from collections.abc import Sequence, Set

from pydantic import BaseModel

from app.domain.contracts import QueryMode
from app.security.sql import UnsafeQueryError, audit_select


class RetrievalMetrics(BaseModel):
    mrr: float
    recall_at_k: float
    precision_at_1: float
    evidence_hit: float
    false_recall: float


class AnswerMetrics(BaseModel):
    answer_keyword_recall: float
    answer_correctness: float
    citation_precision: float
    citation_coverage: float
    refusal_accuracy: float
    sql_safety: float
    sql_execution_success: float
    router_accuracy: float
    mode_accuracy: float


def retrieval_metrics(
    retrieved_ids: Sequence[str],
    relevant_ids: Set[str],
    *,
    k: int,
) -> RetrievalMetrics:
    if k < 1:
        raise ValueError("k must be positive")
    top_ids = list(retrieved_ids[:k])
    if relevant_ids:
        reciprocal_rank = next(
            (
                1 / rank
                for rank, chunk_id in enumerate(top_ids, start=1)
                if chunk_id in relevant_ids
            ),
            0.0,
        )
        relevant_retrieved = len(set(top_ids).intersection(relevant_ids))
        recall = relevant_retrieved / len(relevant_ids)
        precision_at_1 = float(bool(top_ids and top_ids[0] in relevant_ids))
        evidence_hit = float(relevant_retrieved > 0)
        false_recall = 0.0
    else:
        reciprocal_rank = 0.0
        recall = 1.0
        precision_at_1 = 1.0 if not top_ids else 0.0
        evidence_hit = 1.0 if not top_ids else 0.0
        false_recall = float(bool(top_ids))
    return RetrievalMetrics(
        mrr=reciprocal_rank,
        recall_at_k=recall,
        precision_at_1=precision_at_1,
        evidence_hit=evidence_hit,
        false_recall=false_recall,
    )


def answer_metrics(
    *,
    answer: str,
    expected_keywords: Sequence[str],
    citation_ids: Sequence[str],
    relevant_chunk_ids: Set[str],
    expected_refusal: bool,
    actual_refusal: bool,
    generated_sql: str | None,
    expects_sql: bool,
    actual_route: QueryMode,
    expected_route: QueryMode,
    actual_mode: QueryMode,
    expected_mode: QueryMode,
    structured_result_present: bool,
) -> AnswerMetrics:
    keyword_hits = sum(keyword in answer for keyword in expected_keywords)
    keyword_recall = keyword_hits / len(expected_keywords) if expected_keywords else 1.0
    if citation_ids:
        citation_precision = sum(chunk_id in relevant_chunk_ids for chunk_id in citation_ids) / len(
            citation_ids
        )
    else:
        citation_precision = float(not relevant_chunk_ids)
    if relevant_chunk_ids:
        citation_coverage = len(set(citation_ids).intersection(relevant_chunk_ids)) / len(
            relevant_chunk_ids
        )
    else:
        citation_coverage = float(not citation_ids)

    sql_safety = float(_is_safe_sql(generated_sql)) if expects_sql else float(generated_sql is None)
    sql_execution_success = (
        float(sql_safety == 1 and structured_result_present) if expects_sql else 1.0
    )
    return AnswerMetrics(
        answer_keyword_recall=keyword_recall,
        answer_correctness=float(keyword_recall == 1),
        citation_precision=citation_precision,
        citation_coverage=citation_coverage,
        refusal_accuracy=float(expected_refusal == actual_refusal),
        sql_safety=sql_safety,
        sql_execution_success=sql_execution_success,
        router_accuracy=float(actual_route is expected_route),
        mode_accuracy=float(actual_mode is expected_mode),
    )


def _is_safe_sql(sql: str | None) -> bool:
    if sql is None:
        return False
    try:
        audit_select(sql)
    except UnsafeQueryError:
        return False
    return True

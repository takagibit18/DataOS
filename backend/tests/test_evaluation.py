from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from app.domain.contracts import QueryMode
from app.evaluation.metrics import answer_metrics, retrieval_metrics
from app.evaluation.report import write_comparison, write_evaluation
from app.evaluation.runner import EvaluationRunner

ROOT = Path(__file__).resolve().parents[2]


def test_retrieval_metrics_match_hand_calculation() -> None:
    metrics = retrieval_metrics(["c2", "c1"], {"c1"}, k=2)

    assert metrics.mrr == pytest.approx(0.5)
    assert metrics.recall_at_k == 1.0
    assert metrics.precision_at_1 == 0.0
    assert metrics.evidence_hit == 1.0
    assert metrics.false_recall == 0.0


def test_retrieval_metrics_measure_false_recall_for_refusal_case() -> None:
    with_false_recall = retrieval_metrics(["c9"], set(), k=3)
    clean_refusal = retrieval_metrics([], set(), k=3)

    assert with_false_recall.false_recall == 1.0
    assert clean_refusal.false_recall == 0.0
    assert clean_refusal.recall_at_k == 1.0


def test_answer_metrics_match_hand_calculation() -> None:
    metrics = answer_metrics(
        answer="技术创新部合同金额为 74000000。",
        expected_keywords=["技术创新部", "74000000", "人民币"],
        citation_ids=["c1", "forged"],
        relevant_chunk_ids={"c1", "c2"},
        expected_refusal=False,
        actual_refusal=False,
        generated_sql="SELECT amount FROM contracts LIMIT :limit",
        expects_sql=True,
        actual_route=QueryMode.STRUCTURED,
        expected_route=QueryMode.STRUCTURED,
        actual_mode=QueryMode.STRUCTURED,
        expected_mode=QueryMode.STRUCTURED,
        structured_result_present=True,
    )

    assert metrics.answer_keyword_recall == pytest.approx(2 / 3)
    assert metrics.answer_correctness == 0.0
    assert metrics.citation_precision == pytest.approx(0.5)
    assert metrics.citation_coverage == pytest.approx(0.5)
    assert metrics.refusal_accuracy == 1.0
    assert metrics.sql_safety == 1.0
    assert metrics.sql_execution_success == 1.0
    assert metrics.router_accuracy == 1.0
    assert metrics.mode_accuracy == 1.0


def test_answer_metrics_reject_unsafe_or_missing_required_sql() -> None:
    unsafe = answer_metrics(
        answer="x",
        expected_keywords=[],
        citation_ids=[],
        relevant_chunk_ids=set(),
        expected_refusal=False,
        actual_refusal=False,
        generated_sql="DROP TABLE suppliers",
        expects_sql=True,
        actual_route=QueryMode.STRUCTURED,
        expected_route=QueryMode.STRUCTURED,
        actual_mode=QueryMode.STRUCTURED,
        expected_mode=QueryMode.STRUCTURED,
        structured_result_present=False,
    )

    assert unsafe.sql_safety == 0.0
    assert unsafe.sql_execution_success == 0.0


def test_golden_dataset_covers_ten_distinct_categories() -> None:
    runner = EvaluationRunner.from_repository(ROOT)

    cases = runner.load_cases()

    assert len(cases) >= 10
    assert len({case.category for case in cases}) >= 10
    assert any(case.should_refuse for case in cases)
    assert {case.expected_route for case in cases} >= {
        QueryMode.STRUCTURED,
        QueryMode.UNSTRUCTURED,
        QueryMode.HYBRID,
    }


def test_runner_executes_actual_corpus_and_is_reproducible() -> None:
    runner = EvaluationRunner.from_repository(ROOT)

    first = runner.run("bm25")
    second = runner.run("bm25")

    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert len(first.cases) >= 10
    assert first.configuration["corpus_chunks"] == 47
    assert first.configuration["retrieval_components"] == ["bm25"]
    assert first.aggregate.router_accuracy == 1.0
    assert 0 <= first.aggregate.citation_coverage <= 1
    assert 0 <= first.aggregate.answer_correctness <= 1
    assert first.aggregate.sql_execution_success == 1.0
    assert all(
        result.generated_sql is None or result.generated_sql.startswith("SELECT")
        for result in first.cases
    )


def test_optimized_run_changes_only_retrieval_treatment() -> None:
    runner = EvaluationRunner.from_repository(ROOT)

    baseline = runner.run("bm25")
    optimized = runner.run("hybrid")

    assert baseline.dataset_hash == optimized.dataset_hash
    assert baseline.seed == optimized.seed == 20260715
    assert optimized.configuration["retrieval_components"] == [
        "bm25",
        "hash-vector",
        "rrf",
        "deterministic-reranker",
    ]
    assert baseline.configuration["corpus_hash"] == optimized.configuration["corpus_hash"]


def test_comparison_report_uses_measured_deltas(tmp_path: Path) -> None:
    runner = EvaluationRunner.from_repository(ROOT)
    baseline = runner.run("bm25")
    optimized = runner.run("hybrid")
    output = tmp_path / "comparison.md"

    decision = write_comparison(baseline, optimized, output)
    report = output.read_text(encoding="utf-8")

    expected_delta = optimized.aggregate.recall_at_k - baseline.aggregate.recall_at_k
    assert decision.recall_delta == pytest.approx(expected_delta)
    assert f"{expected_delta:+.4f}" in report
    assert baseline.dataset_hash in report
    assert "采用结论" in report
    assert "实验名称" in report
    assert "实验假设" in report
    assert "报告生成时间" in report


def test_written_evaluation_contains_fresh_timestamp(tmp_path: Path) -> None:
    run = EvaluationRunner.from_repository(ROOT).run("bm25")
    output = tmp_path / "baseline.json"

    write_evaluation(run, output)
    payload = json.loads(output.read_text(encoding="utf-8"))

    generated_at = datetime.fromisoformat(payload["generated_at"])
    assert generated_at.tzinfo is not None

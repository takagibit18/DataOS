from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from app.evaluation.runner import EvaluationRun


class ComparisonDecision(BaseModel):
    adopted: bool
    recall_delta: float
    false_recall_delta: float
    precision_at_1_delta: float
    reason: str


def write_evaluation(run: EvaluationRun, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        run.model_dump_json(indent=2),
        encoding="utf-8",
    )


def write_comparison(
    baseline: EvaluationRun,
    optimized: EvaluationRun,
    output: Path,
) -> ComparisonDecision:
    if baseline.dataset_hash != optimized.dataset_hash:
        raise ValueError("cannot compare runs with different golden datasets")
    recall_delta = optimized.aggregate.recall_at_k - baseline.aggregate.recall_at_k
    false_recall_delta = (
        optimized.aggregate.false_recall_rate - baseline.aggregate.false_recall_rate
    )
    precision_delta = (
        optimized.aggregate.precision_at_1 - baseline.aggregate.precision_at_1
    )
    adopted = recall_delta > 0 and false_recall_delta <= 0
    if adopted:
        reason = "Recall@K 实测提升，且无答案误召回率未上升。"
    elif recall_delta <= 0:
        reason = "Recall@K 未实测提升，暂不采用优化检索栈。"
    else:
        reason = "虽然 Recall@K 提升，但无答案误召回率上升，暂不采用。"
    decision = ComparisonDecision(
        adopted=adopted,
        recall_delta=recall_delta,
        false_recall_delta=false_recall_delta,
        precision_at_1_delta=precision_delta,
        reason=reason,
    )
    metric_names = (
        "mrr",
        "recall_at_k",
        "precision_at_1",
        "evidence_hit_rate",
        "false_recall_rate",
        "answer_keyword_recall",
        "citation_precision",
        "refusal_accuracy",
        "sql_safety",
        "router_accuracy",
        "mode_accuracy",
        "case_pass_rate",
    )
    lines = [
        "# DataOS 检索实验对比",
        "",
        f"- 黄金集哈希：`{baseline.dataset_hash}`",
        f"- 固定随机种子：`{baseline.seed}`",
        f"- 基线：`{baseline.strategy}`，处理栈 `{baseline.configuration['retrieval_components']}`",
        (
            f"- 优化：`{optimized.strategy}`，处理栈 "
            f"`{optimized.configuration['retrieval_components']}`"
        ),
        "",
        "| 指标 | 基线 | 优化 | 差值 |",
        "|---|---:|---:|---:|",
    ]
    for name in metric_names:
        before = float(getattr(baseline.aggregate, name))
        after = float(getattr(optimized.aggregate, name))
        lines.append(f"| {name} | {before:.4f} | {after:.4f} | {after - before:+.4f} |")
    lines.extend(
        (
            "",
            "## 采用结论",
            "",
            f"**{'采用' if adopted else '不采用'}。** {reason}",
            "",
            "## 可观测副作用",
            "",
            f"- Precision@1 差值：{precision_delta:+.4f}。",
            f"- 无答案误召回率差值：{false_recall_delta:+.4f}。",
            "- 本报告只陈述上述运行产物中的实测值，不外推线上效果。",
            "",
        )
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    return decision

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.evaluation.report import write_comparison, write_evaluation  # noqa: E402
from app.evaluation.runner import EvaluationRun, EvaluationRunner  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the deterministic DataOS evaluation"
    )
    parser.add_argument("--strategy", choices=("bm25", "hybrid"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--report", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    runner = EvaluationRunner.from_repository(ROOT)
    run = runner.run(args.strategy)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    write_evaluation(run, output)
    print(
        f"strategy={run.strategy} cases={len(run.cases)} "
        f"recall_at_k={run.aggregate.recall_at_k:.4f} "
        f"false_recall_rate={run.aggregate.false_recall_rate:.4f}"
    )
    if args.compare is not None:
        compare_path = (
            args.compare if args.compare.is_absolute() else ROOT / args.compare
        )
        baseline = EvaluationRun.model_validate_json(
            compare_path.read_text(encoding="utf-8")
        )
        report_path = args.report or output.with_name("comparison.md")
        if not report_path.is_absolute():
            report_path = ROOT / report_path
        decision = write_comparison(baseline, run, report_path)
        print(f"adopted={decision.adopted} report={report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

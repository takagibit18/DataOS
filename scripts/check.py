from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(command: Sequence[str]) -> None:
    started = time.perf_counter()
    print(f"\n$ {subprocess.list2cmdline(list(command))}", flush=True)
    completed = subprocess.run(command, cwd=ROOT, check=False)
    elapsed = time.perf_counter() - started
    print(f"exit={completed.returncode} duration={elapsed:.2f}s", flush=True)
    if completed.returncode != 0:
        raise RuntimeError(f"quality command failed with exit {completed.returncode}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run DataOS quality gates")
    parser.add_argument("--skip-eval", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if npm is None:
        raise RuntimeError("npm is required for frontend quality gates")
    python = sys.executable
    commands: list[list[str]] = [
        [python, "-m", "ruff", "format", "--check", "backend", "scripts"],
        [python, "-m", "ruff", "check", "backend", "scripts"],
        [
            python,
            "-m",
            "mypy",
            "--config-file",
            "backend/pyproject.toml",
            "backend/app",
            "scripts",
        ],
        [python, "-m", "pytest", "backend/tests", "-q"],
        [npm, "--prefix", "frontend", "run", "lint"],
        [npm, "--prefix", "frontend", "run", "typecheck"],
        [npm, "--prefix", "frontend", "test", "--", "--run"],
        [npm, "--prefix", "frontend", "run", "build"],
    ]
    if not args.skip_eval:
        commands.extend(
            [
                [
                    python,
                    "scripts/run_eval.py",
                    "--strategy",
                    "bm25",
                    "--output",
                    "artifacts/eval/baseline.json",
                ],
                [
                    python,
                    "scripts/run_eval.py",
                    "--strategy",
                    "hybrid",
                    "--output",
                    "artifacts/eval/optimized.json",
                    "--compare",
                    "artifacts/eval/baseline.json",
                    "--report",
                    "artifacts/eval/comparison.md",
                ],
            ]
        )
    for command in commands:
        _run(command)
    print("\nAll DataOS quality gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

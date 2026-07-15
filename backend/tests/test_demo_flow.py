from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from scripts.smoke_demo import run_demo

ROOT = Path(__file__).resolve().parents[2]


def test_fresh_database_demo_flow(tmp_path: Path) -> None:
    summary = run_demo(
        database_path=tmp_path / "demo.db",
        upload_dir=tmp_path / "uploads",
    )

    assert summary.seeded_suppliers == 10
    assert summary.ingested_documents == 16
    assert summary.ingested_types == {"pdf", "docx", "xlsx", "csv", "md", "txt"}
    assert summary.query_modes == {
        "STRUCTURED",
        "UNSTRUCTURED",
        "HYBRID",
        "NO_ANSWER",
    }


def test_smoke_demo_cli_runs_from_repository_root(tmp_path: Path) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "scripts/smoke_demo.py",
            "--database",
            str(tmp_path / "cli.db"),
            "--upload-dir",
            str(tmp_path / "cli-uploads"),
            "--reset",
        ],
        cwd=ROOT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout)["query_modes"] == [
        "HYBRID",
        "NO_ANSWER",
        "STRUCTURED",
        "UNSTRUCTURED",
    ]

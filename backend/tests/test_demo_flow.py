from __future__ import annotations

from pathlib import Path

from scripts.smoke_demo import run_demo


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

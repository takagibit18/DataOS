from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = ROOT / "backend"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api.dependencies import AppServices  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.core.database import Database  # noqa: E402
from app.normalization.rules import RuleCatalog  # noqa: E402
from app.retrieval.service import RetrievalConfig  # noqa: E402
from app.semantic_layer.catalog import SemanticCatalog  # noqa: E402
from scripts.seed import SeedRunSummary, initialize_repository  # noqa: E402


DEMO_QUESTIONS: tuple[tuple[str, str], ...] = (
    ("哪个部门的合同总金额最高？", "STRUCTURED"),
    ("星海数科第二版测试报告中的主要技术短板是什么？", "UNSTRUCTURED"),
    ("合同金额最高的供应商在测试报告中有哪些交付风险？", "HYBRID"),
    ("火星量子传送门专利编号是什么？", "NO_ANSWER"),
)


@dataclass(frozen=True)
class DemoSummary:
    database_path: str
    seeded_suppliers: int
    ingested_documents: int
    ingested_chunks: int
    ingested_types: set[str]
    query_modes: set[str]
    query_results: list[dict[str, Any]]

    def to_json_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["ingested_types"] = sorted(self.ingested_types)
        payload["query_modes"] = sorted(self.query_modes)
        return payload


def _build_services(database: Database, database_path: Path) -> AppServices:
    settings = Settings(
        database_url=f"sqlite+pysqlite:///{database_path.resolve().as_posix()}",
        data_dir=database_path.resolve().parent,
        artifact_dir=ROOT / "artifacts",
    )
    return AppServices(
        settings=settings,
        database=database,
        semantic_catalog=SemanticCatalog.from_yaml(
            ROOT / "configs" / "semantic_layer.yml"
        ),
        normalization_catalog=RuleCatalog.from_yaml(
            ROOT / "configs" / "normalization.yml"
        ),
        retrieval_config=RetrievalConfig.from_yaml(ROOT / "configs" / "retrieval.yml"),
    )


def run_demo(
    *,
    database_path: Path,
    upload_dir: Path,
    reset: bool = False,
) -> DemoSummary:
    seeded: SeedRunSummary = initialize_repository(
        database_path=database_path,
        upload_dir=upload_dir,
        reset=reset,
    )
    database = Database(f"sqlite+pysqlite:///{database_path.resolve().as_posix()}")
    services = _build_services(database, database_path)
    results: list[dict[str, Any]] = []
    try:
        with database.session() as session:
            orchestrator = services.orchestrator(session)
            for question, expected_mode in DEMO_QUESTIONS:
                response = orchestrator.query(question)
                actual_mode = response.query_mode.value
                if actual_mode != expected_mode:
                    raise RuntimeError(
                        f"demo mode mismatch for {question!r}: "
                        f"expected {expected_mode}, received {actual_mode}"
                    )
                results.append(
                    {
                        "question": question,
                        "mode": actual_mode,
                        "answer": response.answer,
                        "confidence": response.confidence,
                        "citation_count": len(response.citations),
                        "trace_id": response.trace_id,
                    }
                )
    finally:
        database.dispose()

    return DemoSummary(
        database_path=seeded.database_path,
        seeded_suppliers=seeded.seeded_suppliers,
        ingested_documents=seeded.ingested_documents,
        ingested_chunks=seeded.ingested_chunks,
        ingested_types=seeded.ingested_types,
        query_modes={str(result["mode"]) for result in results},
        query_results=results,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the deterministic DataOS demo flow"
    )
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "dataos.db")
    parser.add_argument("--upload-dir", type=Path, default=ROOT / "data" / "uploads")
    parser.add_argument("--reset", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = run_demo(
        database_path=args.database,
        upload_dir=args.upload_dir,
        reset=args.reset,
    )
    print(json.dumps(summary.to_json_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import Database  # noqa: E402
from app.domain.models import Base, Document, DocumentChunk, Supplier  # noqa: E402
from app.ingestion.base import DocumentMetadata, IngestionInput  # noqa: E402
from app.ingestion.registry import default_registry  # noqa: E402
from app.ingestion.service import IngestionService  # noqa: E402
from app.normalization.rules import RuleCatalog  # noqa: E402
from app.normalization.service import Normalizer  # noqa: E402
from app.storage.seed import seed_business_data  # noqa: E402


@dataclass(frozen=True)
class SeedRunSummary:
    database_path: str
    seeded_suppliers: int
    ingested_documents: int
    ingested_chunks: int
    ingested_types: set[str]
    ingestion_status: str

    def to_json_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["ingested_types"] = sorted(self.ingested_types)
        return payload


def initialize_repository(
    *,
    database_path: Path,
    upload_dir: Path,
    reset: bool = False,
    repository_root: Path = ROOT,
) -> SeedRunSummary:
    """Create the local schema, seed synthetic business data and ingest the corpus."""
    resolved_database = database_path.resolve()
    resolved_database.parent.mkdir(parents=True, exist_ok=True)
    upload_dir.resolve().mkdir(parents=True, exist_ok=True)
    if reset and resolved_database.exists():
        resolved_database.unlink()

    database = Database(f"sqlite+pysqlite:///{resolved_database.as_posix()}")
    try:
        Base.metadata.create_all(database.engine)
        raw_dir = repository_root / "data" / "raw"
        manifest_payload = json.loads(
            (raw_dir / "document_manifest.json").read_text(encoding="utf-8")
        )
        if not isinstance(manifest_payload, list):
            raise ValueError("document manifest must be a list")

        normalization_catalog = RuleCatalog.from_yaml(
            repository_root / "configs" / "normalization.yml"
        )
        with database.session() as session:
            seed_business_data(session)
            ingestion = IngestionService(
                session,
                default_registry(),
                Normalizer(normalization_catalog),
                upload_dir,
            ).ingest_files(
                [
                    IngestionInput(
                        path=raw_dir / str(entry["file_name"]),
                        metadata=DocumentMetadata(**entry["metadata"]),
                    )
                    for entry in manifest_payload
                ]
            )
            if ingestion.failed_files:
                failures = [
                    item.model_dump(mode="json")
                    for item in ingestion.files
                    if item.status == "FAILED"
                ]
                raise RuntimeError(f"sample ingestion failed: {failures}")

            suppliers = session.scalar(select(func.count(Supplier.id))) or 0
            documents = session.scalar(select(func.count(Document.id))) or 0
            chunks = session.scalar(select(func.count(DocumentChunk.id))) or 0
            file_types = set(session.scalars(select(Document.file_type)).all())

        return SeedRunSummary(
            database_path=str(resolved_database),
            seeded_suppliers=suppliers,
            ingested_documents=documents,
            ingested_chunks=chunks,
            ingested_types=file_types,
            ingestion_status=ingestion.status,
        )
    finally:
        database.dispose()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Initialize DataOS with deterministic synthetic data and documents"
    )
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "dataos.db")
    parser.add_argument("--upload-dir", type=Path, default=ROOT / "data" / "uploads")
    parser.add_argument("--reset", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = initialize_repository(
        database_path=args.database,
        upload_dir=args.upload_dir,
        reset=args.reset,
    )
    print(json.dumps(summary.to_json_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

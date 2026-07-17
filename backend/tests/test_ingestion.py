from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.domain.models import Base, Document, DocumentChunk, IngestionFile, IngestionJob
from app.ingestion.base import DocumentMetadata, IngestionInput
from app.ingestion.registry import default_registry
from app.ingestion.service import IngestionService
from app.normalization.rules import RuleCatalog
from app.normalization.service import Normalizer
from app.storage.seed import seed_business_data

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db_session:
        seed_business_data(db_session)
        yield db_session
    engine.dispose()


@pytest.fixture
def service(session: Session, tmp_path: Path) -> IngestionService:
    normalizer = Normalizer(RuleCatalog.from_yaml(ROOT / "configs" / "normalization.yml"))
    return IngestionService(session, default_registry(), normalizer, tmp_path / "uploads")


def test_ingestion_normalizes_entities_and_persists_preview(
    service: IngestionService,
    session: Session,
    tmp_path: Path,
) -> None:
    source = tmp_path / "stellar-risk.md"
    source.write_text("# Risk\n旧版驱动存在兼容性风险。", encoding="utf-8")

    result = service.ingest_files(
        [
            IngestionInput(
                path=source,
                metadata=DocumentMetadata(
                    supplier_name="Stellar Data",
                    product_name="星图平台",
                    document_type="TEST_REPORT",
                    document_version="2.0",
                    access_tags=["procurement"],
                ),
            )
        ]
    )

    failures = [
        (file.file_name, file.error_code, file.error_message)
        for file in result.files
        if file.status == "FAILED"
    ]
    assert result.status == "COMPLETED", failures
    assert result.succeeded_files == 1
    document = session.scalar(select(Document))
    assert document is not None
    assert document.supplier_id == "supplier-stellar"
    assert document.product_id == "product-atlas"
    assert document.version == "2.0"
    assert document.chunks[0].source_location.startswith("section:")
    assert result.files[0].preview.startswith("Risk")


def test_repeated_ingestion_is_idempotent(
    service: IngestionService,
    session: Session,
    tmp_path: Path,
) -> None:
    source = tmp_path / "same.txt"
    source.write_text("Deterministic content", encoding="utf-8")
    item = IngestionInput(path=source, metadata=DocumentMetadata(document_version="1.0"))

    first = service.ingest_files([item])
    second = service.ingest_files([item])

    assert first.files[0].document_id == second.files[0].document_id
    assert second.files[0].duplicate is True
    assert session.scalar(select(func.count(Document.id))) == 1
    assert session.scalar(select(func.count(DocumentChunk.id))) == 1


def test_one_bad_file_does_not_fail_batch(
    service: IngestionService,
    session: Session,
    tmp_path: Path,
) -> None:
    valid = tmp_path / "valid.md"
    valid.write_text("# Valid\nUsable evidence.", encoding="utf-8")
    invalid = tmp_path / "invalid.exe"
    invalid.write_bytes(b"MZ")

    result = service.ingest_files(
        [
            IngestionInput(path=valid, metadata=DocumentMetadata()),
            IngestionInput(path=invalid, metadata=DocumentMetadata()),
        ]
    )

    assert result.status == "PARTIAL"
    assert result.succeeded_files == 1
    assert result.failed_files == 1
    assert result.files[1].error_code == "UNSUPPORTED_FILE_TYPE"
    assert session.scalar(select(func.count(IngestionJob.id))) == 1
    assert session.scalar(select(func.count(IngestionFile.id))) == 2


def test_same_content_with_new_version_is_retained(
    service: IngestionService,
    session: Session,
    tmp_path: Path,
) -> None:
    source = tmp_path / "versioned.md"
    source.write_text("Versioned facts", encoding="utf-8")

    service.ingest_files(
        [IngestionInput(path=source, metadata=DocumentMetadata(document_version="1.0"))]
    )
    service.ingest_files(
        [IngestionInput(path=source, metadata=DocumentMetadata(document_version="2.0"))]
    )

    assert session.scalar(select(func.count(Document.id))) == 2


def test_repository_sample_manifest_ingests_every_supported_format(
    service: IngestionService,
    session: Session,
) -> None:
    raw_dir = ROOT / "data" / "raw"
    manifest = json.loads((raw_dir / "document_manifest.json").read_text(encoding="utf-8"))
    inputs = [
        IngestionInput(
            path=raw_dir / entry["file_name"],
            metadata=DocumentMetadata(**entry["metadata"]),
        )
        for entry in manifest
    ]

    result = service.ingest_files(inputs)

    failures = [
        (file.file_name, file.error_code, file.error_message)
        for file in result.files
        if file.status == "FAILED"
    ]
    assert result.status == "COMPLETED", failures
    assert result.succeeded_files == len(manifest) == 16
    assert result.failed_files == 0
    assert session.scalar(select(func.count(Document.id))) == 16
    assert {document.file_type for document in session.scalars(select(Document))} == {
        "pdf",
        "docx",
        "xlsx",
        "csv",
        "md",
        "txt",
    }

from __future__ import annotations

import hashlib
import mimetypes
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.domain.models import (
    DataSource,
    Document,
    DocumentChunk,
    IngestionFile,
    IngestionJob,
)
from app.ingestion.base import (
    BatchIngestionResult,
    IngestionFileResult,
    IngestionInput,
    ParserError,
)
from app.ingestion.registry import ParserRegistry
from app.normalization.service import Normalizer
from app.security.files import FileSecurityError, validate_upload
from app.storage.repositories import DocumentRepository


class IngestionService:
    def __init__(
        self,
        session: Session,
        registry: ParserRegistry,
        normalizer: Normalizer,
        upload_dir: Path,
        max_upload_bytes: int = 20 * 1024 * 1024,
    ) -> None:
        self.session = session
        self.registry = registry
        self.normalizer = normalizer
        self.upload_dir = upload_dir
        self.max_upload_bytes = max_upload_bytes

    def ingest_files(self, inputs: list[IngestionInput]) -> BatchIngestionResult:
        ingestion_id = uuid4().hex
        job = IngestionJob(id=ingestion_id, total_files=len(inputs), status="RUNNING")
        self.session.add(job)
        self.session.flush()
        results: list[IngestionFileResult] = []
        succeeded = 0
        failed = 0

        for index, item in enumerate(inputs):
            file_record = IngestionFile(
                id=f"ingestion-file-{ingestion_id}-{index}",
                job_id=ingestion_id,
                file_name=item.path.name,
                status="RUNNING",
            )
            self.session.add(file_record)
            self.session.flush()
            try:
                result = self._ingest_one(item, ingestion_id, file_record)
                succeeded += 1
            except (FileSecurityError, ParserError) as error:
                failed += 1
                file_record.status = "FAILED"
                file_record.error_code = error.code
                file_record.error_message = str(error)
                result = IngestionFileResult(
                    file_name=item.path.name,
                    status="FAILED",
                    error_code=error.code,
                    error_message=str(error),
                )
            except Exception as error:
                failed += 1
                file_record.status = "FAILED"
                file_record.error_code = "INGESTION_ERROR"
                file_record.error_message = str(error)
                result = IngestionFileResult(
                    file_name=item.path.name,
                    status="FAILED",
                    error_code="INGESTION_ERROR",
                    error_message=str(error),
                )
            results.append(result)

        job.succeeded_files = succeeded
        job.failed_files = failed
        job.completed_at = datetime.utcnow()
        job.status = "COMPLETED" if failed == 0 else "FAILED" if succeeded == 0 else "PARTIAL"
        self.session.commit()
        return BatchIngestionResult(
            ingestion_id=ingestion_id,
            status=job.status,
            total_files=len(inputs),
            succeeded_files=succeeded,
            failed_files=failed,
            files=results,
        )

    def _ingest_one(
        self,
        item: IngestionInput,
        ingestion_id: str,
        file_record: IngestionFile,
    ) -> IngestionFileResult:
        content = item.path.read_bytes()
        guessed_type = item.content_type or mimetypes.guess_type(item.path.name)[0]
        validation = validate_upload(
            item.path.name,
            content,
            guessed_type,
            self.max_upload_bytes,
        )
        file_record.file_name = validation.safe_name
        file_record.checksum = validation.checksum
        existing = DocumentRepository(self.session).by_checksum_version(
            validation.checksum,
            item.metadata.document_version,
        )
        if existing is not None:
            preview = existing.chunks[0].text[:500] if existing.chunks else ""
            file_record.document_id = existing.id
            file_record.status = "DUPLICATE"
            file_record.preview = preview
            return IngestionFileResult(
                file_name=validation.safe_name,
                status="DUPLICATE",
                document_id=existing.id,
                duplicate=True,
                preview=preview,
            )

        isolated_dir = (self.upload_dir / ingestion_id).resolve()
        isolated_dir.mkdir(parents=True, exist_ok=True)
        stored_path = (isolated_dir / validation.safe_name).resolve()
        if isolated_dir not in stored_path.parents:
            raise FileSecurityError("resolved upload path escaped isolation directory")
        stored_path.write_bytes(content)
        extracted = self.registry.parse(stored_path, ingestion_id, item.metadata)

        supplier_result = (
            self.normalizer.normalize_entity(item.metadata.supplier_name, "supplier")
            if item.metadata.supplier_name
            else None
        )
        product_result = (
            self.normalizer.normalize_entity(item.metadata.product_name, "product")
            if item.metadata.product_name
            else None
        )
        source_hash = hashlib.sha256(
            f"{validation.checksum}|{item.metadata.document_version}".encode()
        ).hexdigest()
        source_id = f"source-document-{source_hash[:20]}"
        if self.session.get(DataSource, source_id) is None:
            self.session.add(
                DataSource(
                    id=source_id,
                    name=f"文档来源 {validation.safe_name}",
                    source_type=validation.extension.removeprefix(".").upper(),
                    version=item.metadata.document_version,
                    priority=70,
                    uri=f"uploads/{ingestion_id}/{validation.safe_name}",
                    checksum=validation.checksum,
                )
            )
        document_id = f"document-{source_hash[:24]}"
        document = Document(
            id=document_id,
            data_source_id=source_id,
            supplier_id=supplier_result.canonical_id if supplier_result else None,
            product_id=product_result.canonical_id if product_result else None,
            ingestion_id=ingestion_id,
            file_name=validation.safe_name,
            file_type=validation.extension.removeprefix("."),
            document_type=item.metadata.document_type,
            version=item.metadata.document_version,
            data_time=item.metadata.data_time,
            checksum=validation.checksum,
            parse_quality=(
                "DEGRADED"
                if any(chunk.parse_quality.value == "DEGRADED" for chunk in extracted.chunks)
                else "HIGH"
            ),
            source_uri=f"uploads/{ingestion_id}/{validation.safe_name}",
        )
        self.session.add(document)
        self.session.flush()
        for chunk in extracted.chunks:
            self.session.add(
                DocumentChunk(
                    id=chunk.chunk_id,
                    document_id=document_id,
                    chunk_id=chunk.chunk_id,
                    text=chunk.text,
                    title=chunk.title,
                    section_path=chunk.section_path,
                    table_content=chunk.table_content,
                    page_number=chunk.page_number,
                    sheet_name=chunk.sheet_name,
                    source_location=chunk.source_location,
                    supplier_id=document.supplier_id,
                    product_id=document.product_id,
                    access_tags=chunk.access_tags,
                    checksum=chunk.checksum,
                    parse_quality=chunk.parse_quality.value,
                    metadata_json={
                        "supplier_name_raw": item.metadata.supplier_name,
                        "product_name_raw": item.metadata.product_name,
                        "business_domain": item.metadata.business_domain,
                    },
                )
            )
        preview = extracted.chunks[0].text[:500] if extracted.chunks else ""
        file_record.document_id = document_id
        file_record.status = "SUCCEEDED"
        file_record.preview = preview
        return IngestionFileResult(
            file_name=validation.safe_name,
            status="SUCCEEDED",
            document_id=document_id,
            preview=preview,
        )

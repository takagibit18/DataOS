from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from app.domain.contracts import ExtractedChunk, ExtractedDocument, ParseQuality


class ParserError(ValueError):
    code = "PARSE_ERROR"


class DocumentMetadata(BaseModel):
    supplier_name: str | None = None
    product_name: str | None = None
    document_type: str = "OTHER"
    document_version: str = "1.0"
    data_time: datetime | None = None
    access_tags: list[str] = Field(default_factory=lambda: ["public-demo"])
    business_domain: str = "procurement"


class IngestionInput(BaseModel):
    path: Path
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    content_type: str | None = None


class IngestionFileResult(BaseModel):
    file_name: str
    status: str
    document_id: str | None = None
    duplicate: bool = False
    preview: str = ""
    error_code: str | None = None
    error_message: str | None = None


class BatchIngestionResult(BaseModel):
    ingestion_id: str
    status: str
    total_files: int
    succeeded_files: int
    failed_files: int
    files: list[IngestionFileResult] = Field(default_factory=list)


class BaseParser(ABC):
    extensions: tuple[str, ...]

    @abstractmethod
    def parse(
        self,
        path: Path,
        ingestion_id: str,
        metadata: DocumentMetadata,
    ) -> ExtractedDocument:
        raise NotImplementedError

    @staticmethod
    def document_checksum(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @staticmethod
    def build_chunk(
        *,
        text: str,
        source_location: str,
        ingestion_id: str,
        document_checksum: str,
        metadata: DocumentMetadata,
        title: str | None = None,
        section_path: list[str] | None = None,
        table_content: list[list[str]] | None = None,
        page_number: int | None = None,
        sheet_name: str | None = None,
        parse_quality: ParseQuality = ParseQuality.HIGH,
    ) -> ExtractedChunk:
        content_checksum = hashlib.sha256(text.encode("utf-8")).hexdigest()
        chunk_source = "|".join(
            (document_checksum, metadata.document_version, source_location, content_checksum)
        )
        chunk_id = f"chunk-{hashlib.sha256(chunk_source.encode()).hexdigest()[:24]}"
        return ExtractedChunk(
            text=text,
            title=title,
            section_path=section_path or [],
            table_content=table_content or [],
            page_number=page_number,
            sheet_name=sheet_name,
            source_location=source_location,
            supplier_name=metadata.supplier_name,
            product_name=metadata.product_name,
            document_type=metadata.document_type,
            document_version=metadata.document_version,
            data_time=metadata.data_time,
            ingestion_id=ingestion_id,
            chunk_id=chunk_id,
            access_tags=metadata.access_tags,
            checksum=content_checksum,
            parse_quality=parse_quality,
        )


def stringify_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)

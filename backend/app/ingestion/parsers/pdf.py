from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from app.domain.contracts import ExtractedDocument, ParseQuality
from app.ingestion.base import BaseParser, DocumentMetadata, ParserError


class PDFParser(BaseParser):
    extensions = (".pdf",)

    def parse(
        self,
        path: Path,
        ingestion_id: str,
        metadata: DocumentMetadata,
    ) -> ExtractedDocument:
        checksum = self.document_checksum(path)
        warnings: list[str] = []
        chunks = []
        try:
            reader = PdfReader(path)
            for page_number, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                quality = ParseQuality.HIGH
                if not text:
                    text = "[该页未提取到可读文本，原始页面已保留供人工复核]"
                    quality = ParseQuality.DEGRADED
                    warnings.append(f"page {page_number}: no extractable text")
                chunks.append(
                    self.build_chunk(
                        text=text,
                        title=path.stem,
                        source_location=f"page:{page_number}",
                        ingestion_id=ingestion_id,
                        document_checksum=checksum,
                        metadata=metadata,
                        page_number=page_number,
                        parse_quality=quality,
                    )
                )
        except Exception as error:
            raise ParserError(f"failed to parse PDF: {error}") from error
        return ExtractedDocument(
            file_name=path.name,
            file_type="pdf",
            title=path.stem,
            checksum=checksum,
            ingestion_id=ingestion_id,
            chunks=chunks,
            metadata=metadata.model_dump(mode="json"),
            warnings=warnings,
        )

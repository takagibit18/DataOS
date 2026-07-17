from __future__ import annotations

import csv
from pathlib import Path

from app.domain.contracts import ExtractedDocument
from app.ingestion.base import BaseParser, DocumentMetadata, ParserError


class CSVParser(BaseParser):
    extensions = (".csv",)

    def parse(
        self,
        path: Path,
        ingestion_id: str,
        metadata: DocumentMetadata,
    ) -> ExtractedDocument:
        checksum = self.document_checksum(path)
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = [[cell.strip() for cell in row] for row in csv.reader(handle)]
        except Exception as error:
            raise ParserError(f"failed to parse CSV: {error}") from error
        text = "\n".join(" | ".join(row) for row in rows)
        chunk = self.build_chunk(
            text=text,
            title=path.stem,
            table_content=rows,
            source_location="rows:1-end",
            ingestion_id=ingestion_id,
            document_checksum=checksum,
            metadata=metadata,
        )
        return ExtractedDocument(
            file_name=path.name,
            file_type="csv",
            title=path.stem,
            checksum=checksum,
            ingestion_id=ingestion_id,
            chunks=[chunk],
            metadata=metadata.model_dump(mode="json"),
        )

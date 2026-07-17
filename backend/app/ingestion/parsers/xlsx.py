from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from app.domain.contracts import ExtractedDocument
from app.ingestion.base import BaseParser, DocumentMetadata, ParserError, stringify_cell


class XLSXParser(BaseParser):
    extensions = (".xlsx",)

    def parse(
        self,
        path: Path,
        ingestion_id: str,
        metadata: DocumentMetadata,
    ) -> ExtractedDocument:
        checksum = self.document_checksum(path)
        chunks = []
        try:
            workbook = load_workbook(path, read_only=True, data_only=True)
            for worksheet in workbook.worksheets:
                rows = [
                    [stringify_cell(value) for value in row]
                    for row in worksheet.iter_rows(values_only=True)
                    if any(value is not None for value in row)
                ]
                if not rows:
                    continue
                text = "\n".join(" | ".join(row) for row in rows)
                chunks.append(
                    self.build_chunk(
                        text=text,
                        title=path.stem,
                        table_content=rows,
                        sheet_name=worksheet.title,
                        source_location=f"sheet:{worksheet.title}",
                        ingestion_id=ingestion_id,
                        document_checksum=checksum,
                        metadata=metadata,
                    )
                )
            workbook.close()
        except Exception as error:
            raise ParserError(f"failed to parse XLSX: {error}") from error
        return ExtractedDocument(
            file_name=path.name,
            file_type="xlsx",
            title=path.stem,
            checksum=checksum,
            ingestion_id=ingestion_id,
            chunks=chunks,
            metadata=metadata.model_dump(mode="json"),
        )

from __future__ import annotations

from pathlib import Path

from docx import Document as WordDocument

from app.domain.contracts import ExtractedDocument
from app.ingestion.base import BaseParser, DocumentMetadata, ParserError


class DOCXParser(BaseParser):
    extensions = (".docx",)

    def parse(
        self,
        path: Path,
        ingestion_id: str,
        metadata: DocumentMetadata,
    ) -> ExtractedDocument:
        checksum = self.document_checksum(path)
        chunks = []
        section_path: list[str] = []
        try:
            document = WordDocument(str(path))
            title = document.core_properties.title or path.stem
            for paragraph_index, paragraph in enumerate(document.paragraphs, start=1):
                text = paragraph.text.strip()
                if not text:
                    continue
                style_name = paragraph.style.name if paragraph.style else ""
                if style_name.startswith("Heading"):
                    try:
                        level = int(style_name.rsplit(" ", maxsplit=1)[-1])
                    except ValueError:
                        level = 1
                    section_path = [*section_path[: level - 1], text]
                    continue
                chunks.append(
                    self.build_chunk(
                        text=text,
                        title=title,
                        section_path=list(section_path),
                        source_location=f"paragraph:{paragraph_index}",
                        ingestion_id=ingestion_id,
                        document_checksum=checksum,
                        metadata=metadata,
                    )
                )
            for table_index, table in enumerate(document.tables, start=1):
                rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
                table_text = "\n".join(" | ".join(row) for row in rows)
                chunks.append(
                    self.build_chunk(
                        text=table_text,
                        title=title,
                        section_path=list(section_path),
                        table_content=rows,
                        source_location=f"table:{table_index}",
                        ingestion_id=ingestion_id,
                        document_checksum=checksum,
                        metadata=metadata,
                    )
                )
        except Exception as error:
            raise ParserError(f"failed to parse DOCX: {error}") from error
        return ExtractedDocument(
            file_name=path.name,
            file_type="docx",
            title=title,
            checksum=checksum,
            ingestion_id=ingestion_id,
            chunks=chunks,
            metadata=metadata.model_dump(mode="json"),
        )

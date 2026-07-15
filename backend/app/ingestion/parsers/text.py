from __future__ import annotations

import re
from pathlib import Path

from app.domain.contracts import ExtractedDocument
from app.ingestion.base import BaseParser, DocumentMetadata, ParserError


class TextParser(BaseParser):
    extensions = (".txt", ".md")

    def parse(
        self,
        path: Path,
        ingestion_id: str,
        metadata: DocumentMetadata,
    ) -> ExtractedDocument:
        checksum = self.document_checksum(path)
        try:
            raw_text = path.read_text(encoding="utf-8-sig")
        except Exception as error:
            raise ParserError(f"failed to parse text: {error}") from error
        chunks = []
        sections = self._sections(raw_text)
        for index, (heading, body) in enumerate(sections, start=1):
            text = "\n".join(part for part in (heading, body.strip()) if part).strip()
            if not text:
                continue
            location = f"section:{heading or index}"
            chunks.append(
                self.build_chunk(
                    text=text,
                    title=path.stem,
                    section_path=[heading] if heading else [],
                    source_location=location,
                    ingestion_id=ingestion_id,
                    document_checksum=checksum,
                    metadata=metadata,
                )
            )
        return ExtractedDocument(
            file_name=path.name,
            file_type=path.suffix.lower().removeprefix("."),
            title=path.stem,
            checksum=checksum,
            ingestion_id=ingestion_id,
            chunks=chunks,
            metadata=metadata.model_dump(mode="json"),
        )

    @staticmethod
    def _sections(raw_text: str) -> list[tuple[str, str]]:
        sections: list[tuple[str, list[str]]] = [("", [])]
        for line in raw_text.splitlines():
            heading_match = re.match(r"^#{1,6}\s+(.+)$", line.strip())
            if heading_match:
                sections.append((heading_match.group(1).strip(), []))
            else:
                sections[-1][1].append(line)
        return [(heading, "\n".join(lines)) for heading, lines in sections]

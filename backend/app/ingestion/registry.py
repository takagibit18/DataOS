from __future__ import annotations

from pathlib import Path

from app.domain.contracts import ExtractedDocument
from app.ingestion.base import BaseParser, DocumentMetadata, ParserError
from app.ingestion.parsers.csv import CSVParser
from app.ingestion.parsers.docx import DOCXParser
from app.ingestion.parsers.pdf import PDFParser
from app.ingestion.parsers.text import TextParser
from app.ingestion.parsers.xlsx import XLSXParser


class ParserRegistry:
    def __init__(self, parsers: list[BaseParser]) -> None:
        self._parsers = {extension: parser for parser in parsers for extension in parser.extensions}

    @property
    def supported_extensions(self) -> tuple[str, ...]:
        return tuple(sorted(self._parsers))

    def parse(
        self,
        path: Path,
        ingestion_id: str,
        metadata: DocumentMetadata,
    ) -> ExtractedDocument:
        parser = self._parsers.get(path.suffix.lower())
        if parser is None:
            raise ParserError(f"no parser registered for {path.suffix.lower()}")
        return parser.parse(path, ingestion_id, metadata)


def default_registry() -> ParserRegistry:
    return ParserRegistry([PDFParser(), DOCXParser(), XLSXParser(), CSVParser(), TextParser()])

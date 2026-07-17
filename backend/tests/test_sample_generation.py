from __future__ import annotations

import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from pypdf import PdfReader
from scripts.generate_sample_data import generate_document_samples

from app.ingestion.base import DocumentMetadata
from app.ingestion.registry import default_registry


def test_generated_document_samples_are_complete_and_parseable(tmp_path: Path) -> None:
    summary = generate_document_samples(tmp_path)

    assert summary["pdf"] >= 3
    assert summary["docx"] >= 2
    assert summary["md"] >= 3
    assert summary["txt"] >= 1

    manifest = json.loads((tmp_path / "document_manifest.json").read_text(encoding="utf-8"))
    assert len(manifest) == sum(summary.values())
    registry = default_registry()
    for entry in manifest:
        path = tmp_path / entry["file_name"]
        assert path.exists() and path.stat().st_size > 0
        parsed = registry.parse(path, "sample-generation", DocumentMetadata(**entry["metadata"]))
        assert parsed.chunks


def test_generated_samples_contain_version_conflict_and_missing_field(tmp_path: Path) -> None:
    generate_document_samples(tmp_path)
    manifest = json.loads((tmp_path / "document_manifest.json").read_text(encoding="utf-8"))

    stellar_versions = {
        entry["metadata"]["document_version"]
        for entry in manifest
        if entry["metadata"].get("supplier_name") == "星海数科"
        and "test-report" in entry["file_name"]
    }
    missing_supplier = [
        entry for entry in manifest if entry["metadata"].get("supplier_name") is None
    ]

    assert stellar_versions == {"1.0", "2.0"}
    assert missing_supplier


def test_generated_docx_has_exact_table_grid_and_accessible_header(tmp_path: Path) -> None:
    generate_document_samples(tmp_path)
    docx_path = tmp_path / "stellar-atlas-technical-plan-v1.docx"
    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

    with zipfile.ZipFile(docx_path) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))

    table = root.find(".//w:tbl", namespace)
    assert table is not None
    grid_widths = [
        int(column.attrib[f"{{{namespace['w']}}}w"])
        for column in table.findall("./w:tblGrid/w:gridCol", namespace)
    ]
    header_marker = table.find("./w:tr[1]/w:trPr/w:tblHeader", namespace)

    assert grid_widths == [2700, 6660]
    assert header_marker is not None


def test_generated_pdf_embeds_font_and_retains_critical_labels(tmp_path: Path) -> None:
    generate_document_samples(tmp_path)
    pdf_path = tmp_path / "stellar-atlas-test-report-v2.pdf"
    reader = PdfReader(pdf_path)

    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    embedded_font = False
    for page in reader.pages:
        fonts = page["/Resources"].get("/Font", {})
        for font_reference in fonts.values():
            font = font_reference.get_object()
            descriptors = []
            if "/FontDescriptor" in font:
                descriptors.append(font["/FontDescriptor"].get_object())
            for descendant_reference in font.get("/DescendantFonts", []):
                descendant = descendant_reference.get_object()
                if "/FontDescriptor" in descendant:
                    descriptors.append(descendant["/FontDescriptor"].get_object())
            embedded_font = embedded_font or any(
                any(key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3"))
                for descriptor in descriptors
            )

    assert embedded_font is True
    assert "供应商" in text
    assert "主要技术短板" in text
    assert "旧版数据库驱动兼容性不足" in text

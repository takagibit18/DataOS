from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document
from openpyxl import Workbook
from reportlab.pdfgen.canvas import Canvas

from app.domain.contracts import ParseQuality
from app.ingestion.base import DocumentMetadata
from app.ingestion.registry import default_registry


@pytest.fixture
def sample_files(tmp_path: Path) -> dict[str, Path]:
    pdf_path = tmp_path / "compatibility-report.pdf"
    canvas = Canvas(str(pdf_path))
    canvas.drawString(72, 750, "Compatibility report: legacy driver risk remains.")
    canvas.showPage()
    canvas.save()

    docx_path = tmp_path / "security-plan.docx"
    document = Document()
    document.add_heading("Security capabilities", level=1)
    document.add_paragraph("Supports field masking and immutable audit logs.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Control"
    table.cell(0, 1).text = "Status"
    table.cell(1, 0).text = "Encryption"
    table.cell(1, 1).text = "Supported"
    document.save(docx_path)

    xlsx_path = tmp_path / "evaluations.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Scores"
    sheet.append(["supplier", "technical_score"])
    sheet.append(["Stellar Data", 96])
    workbook.save(xlsx_path)

    csv_path = tmp_path / "contracts.csv"
    csv_path.write_text("supplier,amount\n星海数科,1800万元\n", encoding="utf-8-sig")

    markdown_path = tmp_path / "deployment.md"
    markdown_path.write_text(
        "# Deployment\nPrivate deployment supports offline networks.\n\n"
        "## Scenario\nData governance.",
        encoding="utf-8",
    )
    return {
        ".pdf": pdf_path,
        ".docx": docx_path,
        ".xlsx": xlsx_path,
        ".csv": csv_path,
        ".md": markdown_path,
    }


@pytest.mark.parametrize("suffix", [".pdf", ".docx", ".xlsx", ".csv", ".md"])
def test_supported_document_retains_lineage(
    sample_files: dict[str, Path],
    suffix: str,
) -> None:
    metadata = DocumentMetadata(
        supplier_name="Stellar Data",
        product_name="Atlas Governance",
        document_type="TEST_REPORT",
        document_version="2.0",
        access_tags=["procurement"],
    )

    result = default_registry().parse(sample_files[suffix], "ing-001", metadata)

    assert result.chunks
    assert result.file_type == suffix.removeprefix(".")
    assert all(chunk.chunk_id and len(chunk.checksum) == 64 for chunk in result.chunks)
    assert all(chunk.ingestion_id == "ing-001" for chunk in result.chunks)
    assert all(chunk.source_location for chunk in result.chunks)
    assert all(chunk.access_tags == ["procurement"] for chunk in result.chunks)
    assert result.checksum


def test_docx_parser_retains_heading_and_table(sample_files: dict[str, Path]) -> None:
    result = default_registry().parse(
        sample_files[".docx"],
        "ing-docx",
        DocumentMetadata(document_type="TECHNICAL_PLAN"),
    )

    assert any("Security capabilities" in chunk.section_path for chunk in result.chunks)
    assert any(chunk.table_content for chunk in result.chunks)


def test_xlsx_parser_retains_sheet_name_and_typed_values(sample_files: dict[str, Path]) -> None:
    result = default_registry().parse(
        sample_files[".xlsx"],
        "ing-xlsx",
        DocumentMetadata(document_type="EVALUATION_DATA"),
    )

    assert result.chunks[0].sheet_name == "Scores"
    assert ["Stellar Data", "96"] in result.chunks[0].table_content


def test_blank_pdf_page_is_explicitly_degraded(tmp_path: Path) -> None:
    pdf_path = tmp_path / "blank.pdf"
    canvas = Canvas(str(pdf_path))
    canvas.showPage()
    canvas.save()

    result = default_registry().parse(pdf_path, "ing-blank", DocumentMetadata())

    assert result.chunks[0].parse_quality is ParseQuality.DEGRADED
    assert "未提取到可读文本" in result.chunks[0].text
    assert result.warnings

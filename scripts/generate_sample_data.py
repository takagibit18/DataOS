from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from docx import Document as create_document
from docx.document import Document as WordDocument
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


BLUE = RGBColor(0x2E, 0x74, 0xB5)
DARK_BLUE = RGBColor(0x1F, 0x4D, 0x78)
GRAY = RGBColor(0x55, 0x55, 0x55)
PDF_FONT_NAME = "DataOSCJK"
_PDF_FONT_REGISTERED = False


def _set_font(
    run: Any, name: str = "Calibri", size: float = 11, bold: bool = False
) -> None:
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def _configure_docx(document: WordDocument, title: str) -> None:
    section = document.sections[0]
    section.start_type = WD_SECTION.NEW_PAGE
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.1
    for style_name, size, color, before, after in (
        ("Heading 1", 16, BLUE, 16, 8),
        ("Heading 2", 13, BLUE, 12, 6),
        ("Heading 3", 12, DARK_BLUE, 8, 4),
    ):
        style = document.styles[style_name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = color
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)

    document.core_properties.title = title
    document.core_properties.author = "DataOS Synthetic Data Generator"
    document.core_properties.subject = "合成供应商演示材料"
    document.core_properties.keywords = "synthetic, demo, procurement, data governance"

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.LEFT
    header_run = header.add_run("DATAOS | 合成技术材料")
    _set_font(header_run, size=9)
    header_run.font.color.rgb = GRAY
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer_run = footer.add_run("合成数据 | 仅供项目演示")
    _set_font(footer_run, size=9)
    footer_run.font.color.rgb = GRAY


def _add_masthead(
    document: WordDocument, title: str, subtitle: str, metadata: list[tuple[str, str]]
) -> None:
    title_paragraph = document.add_paragraph()
    title_paragraph.paragraph_format.space_after = Pt(4)
    title_run = title_paragraph.add_run(title)
    _set_font(title_run, size=23, bold=True)

    subtitle_paragraph = document.add_paragraph()
    subtitle_paragraph.paragraph_format.space_after = Pt(16)
    subtitle_run = subtitle_paragraph.add_run(subtitle)
    _set_font(subtitle_run, size=14)
    subtitle_run.font.color.rgb = GRAY

    for label, value in metadata:
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(2)
        label_run = paragraph.add_run(f"{label}: ")
        _set_font(label_run, bold=True)
        value_run = paragraph.add_run(value)
        _set_font(value_run)


def _set_cell_margins(
    cell: Any, top: int = 80, start: int = 120, bottom: int = 80, end: int = 120
) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (
        ("top", top),
        ("start", start),
        ("bottom", bottom),
        ("end", end),
    ):
        element = tc_mar.find(qn(f"w:{margin}"))
        if element is None:
            element = OxmlElement(f"w:{margin}")
            tc_mar.append(element)
        element.set(qn("w:w"), str(value))
        element.set(qn("w:type"), "dxa")


def _add_two_column_table(document: WordDocument, rows: list[tuple[str, str]]) -> None:
    table = document.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    widths = (Inches(1.875), Inches(4.625))
    table.rows[0].cells[0].text = "能力项"
    table.rows[0].cells[1].text = "验证结论"
    grid_widths = (2700, 6660)
    for grid_column, width in zip(
        table._tbl.tblGrid.gridCol_lst, grid_widths, strict=True
    ):
        grid_column.set(qn("w:w"), str(width))
    first_row_properties = table.rows[0]._tr.get_or_add_trPr()
    header_marker = OxmlElement("w:tblHeader")
    header_marker.set(qn("w:val"), "true")
    first_row_properties.append(header_marker)
    for left, right in rows:
        cells = table.add_row().cells
        cells[0].text = left
        cells[1].text = right
    for row_index, row in enumerate(table.rows):
        for column_index, cell in enumerate(row.cells):
            cell.width = widths[column_index]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            _set_cell_margins(cell)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                for run in paragraph.runs:
                    _set_font(run, size=10, bold=row_index == 0)
            if row_index == 0:
                shading = OxmlElement("w:shd")
                shading.set(qn("w:fill"), "F2F4F7")
                cell._tc.get_or_add_tcPr().append(shading)
    table_pr = table._tbl.tblPr
    table_width = table_pr.first_child_found_in("w:tblW")
    if table_width is None:
        table_width = OxmlElement("w:tblW")
        table_pr.append(table_width)
    table_width.set(qn("w:w"), "9360")
    table_width.set(qn("w:type"), "dxa")
    table_indent = OxmlElement("w:tblInd")
    table_indent.set(qn("w:w"), "120")
    table_indent.set(qn("w:type"), "dxa")
    table_pr.append(table_indent)


def _write_docx(
    path: Path,
    title: str,
    subtitle: str,
    metadata: list[tuple[str, str]],
    sections: list[tuple[str, list[str]]],
    table_rows: list[tuple[str, str]],
) -> None:
    document = create_document()
    _configure_docx(document, title)
    _add_masthead(document, title, subtitle, metadata)
    for heading, paragraphs in sections:
        document.add_heading(heading, level=1)
        for text in paragraphs:
            document.add_paragraph(text)
    document.add_heading("能力验证矩阵", level=1)
    _add_two_column_table(document, table_rows)
    document.save(str(path))


def _register_pdf_font() -> str:
    global _PDF_FONT_REGISTERED
    if _PDF_FONT_REGISTERED:
        return PDF_FONT_NAME
    configured = os.getenv("DATAOS_CJK_FONT")
    candidates = [
        Path(configured) if configured else None,
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/NotoSansSC-VF.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
    ]
    font_path = next(
        (candidate for candidate in candidates if candidate and candidate.exists()),
        None,
    )
    if font_path is None:
        raise RuntimeError(
            "No embeddable CJK font found; set DATAOS_CJK_FONT to a TrueType font path"
        )
    pdfmetrics.registerFont(TTFont(PDF_FONT_NAME, str(font_path), subfontIndex=0))
    pdfmetrics.registerFontFamily(
        PDF_FONT_NAME,
        normal=PDF_FONT_NAME,
        bold=PDF_FONT_NAME,
        italic=PDF_FONT_NAME,
        boldItalic=PDF_FONT_NAME,
    )
    _PDF_FONT_REGISTERED = True
    return PDF_FONT_NAME


def _pdf_styles() -> tuple[
    ParagraphStyle, ParagraphStyle, ParagraphStyle, ParagraphStyle
]:
    font_name = _register_pdf_font()
    base = getSampleStyleSheet()
    title = ParagraphStyle(
        "DataOSTitle",
        parent=base["Title"],
        fontName=font_name,
        fontSize=22,
        leading=28,
        textColor=colors.HexColor("#0B2545"),
        alignment=TA_CENTER,
        spaceAfter=14,
    )
    heading = ParagraphStyle(
        "DataOSHeading",
        parent=base["Heading2"],
        fontName=font_name,
        fontSize=14,
        leading=19,
        textColor=colors.HexColor("#2E74B5"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body = ParagraphStyle(
        "DataOSBody",
        parent=base["BodyText"],
        fontName=font_name,
        fontSize=10.5,
        leading=16,
        spaceAfter=7,
    )
    meta = ParagraphStyle(
        "DataOSMeta",
        parent=body,
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#555555"),
    )
    return title, heading, body, meta


def _write_pdf(
    path: Path,
    title_text: str,
    metadata: list[tuple[str, str]],
    sections: list[tuple[str, list[str]]],
    findings: list[tuple[str, str]],
) -> None:
    title, heading, body, meta = _pdf_styles()
    font_name = _register_pdf_font()

    def footer(canvas: Any, _document: Any) -> None:
        canvas.saveState()
        canvas.setFont(font_name, 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(
            0.85 * inch, 0.55 * inch, "DataOS 合成测试材料 - 不代表任何真实机构"
        )
        canvas.drawRightString(7.65 * inch, 0.55 * inch, str(canvas.getPageNumber()))
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=title_text,
        author="DataOS Synthetic Data Generator",
    )
    story: list[Any] = [Paragraph(title_text, title)]
    for label, value in metadata:
        story.append(Paragraph(f"<b>{label}:</b> {value}", meta))
    story.append(Spacer(1, 8))
    for section_title, paragraphs in sections:
        story.append(Paragraph(section_title, heading))
        story.extend(Paragraph(text, body) for text in paragraphs)
    story.append(Paragraph("验证发现", heading))
    table_data = [["检查项", "结论"], *findings]
    table = Table(table_data, colWidths=[1.65 * inch, 4.75 * inch], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0B2545")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#C7D0DB")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(table)
    document.build(story, onFirstPage=footer, onLaterPages=footer)


def _entry(
    file_name: str,
    supplier_name: str | None,
    product_name: str | None,
    document_type: str,
    document_version: str,
    data_time: str,
    access_tags: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "file_name": file_name,
        "metadata": {
            "supplier_name": supplier_name,
            "product_name": product_name,
            "document_type": document_type,
            "document_version": document_version,
            "data_time": data_time,
            "access_tags": access_tags or ["procurement", "public-demo"],
            "business_domain": "supplier-governance",
        },
    }


def generate_document_samples(output_dir: Path) -> dict[str, int]:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, Any]] = []

    pdf_specs = (
        (
            "stellar-atlas-test-report-v1.pdf",
            "星图数据治理平台兼容性测试报告 v1.0",
            "星海数科",
            "星图平台",
            "1.0",
            [
                (
                    "测试范围",
                    ["覆盖主流 Linux 环境、标准 JDBC 驱动和批量元数据采集链路。"],
                ),
                (
                    "初版结论",
                    ["18 项核心用例通过 16 项；旧版数据库驱动仍处于补测状态。"],
                ),
            ],
            [("兼容性", "旧版驱动兼容性尚未完全确认"), ("交付", "预计迁移窗口 4 周")],
        ),
        (
            "stellar-atlas-test-report-v2.pdf",
            "星图数据治理平台兼容性测试报告 v2.0",
            "星海数科",
            "Atlas Governance",
            "2.0",
            [
                (
                    "测试范围",
                    ["复测 Linux、国产数据库和离线网络部署链路，共执行 24 项用例。"],
                ),
                (
                    "主要技术短板",
                    [
                        "旧版数据库驱动兼容性不足，必须通过代理适配层接入，批量采集吞吐下降约 12%。"
                    ],
                ),
                (
                    "交付风险",
                    [
                        "代理适配层增加联调工作，迁移窗口可能延长 2 周，但不影响新版本驱动。"
                    ],
                ),
            ],
            [("兼容性", "旧版驱动需代理适配层"), ("交付", "迁移窗口可能延长 2 周")],
        ),
        (
            "cloudridge-nimbus-test-report-v1.pdf",
            "云霄弹性计算服务离线区域测试报告",
            "云岚智算",
            "Nimbus Compute",
            "1.0",
            [
                ("合同关联", ["该服务对应本批合成数据中合同金额最高的供应商。"]),
                (
                    "主要交付风险",
                    [
                        "专有网络迁移工具在完全离线区域无法执行增量同步，交付依赖定制网关。"
                    ],
                ),
                ("进度影响", ["若定制网关未在验收前到货，整体上线可能延期 3 周。"]),
            ],
            [("离线同步", "不支持原生增量同步"), ("交付", "定制网关可能导致 3 周延期")],
        ),
        (
            "horizon-compass-test-report-v1.pdf",
            "罗盘元数据中心兼容性测试报告",
            "远衡软件",
            "Compass Metadata",
            "1.0",
            [
                ("测试结果", ["元数据扫描与血缘解析在主流操作系统上稳定通过。"]),
                (
                    "兼容性问题",
                    [
                        "Windows Server 2012 采集代理不受支持，需升级至 2019 或使用中继节点。"
                    ],
                ),
            ],
            [("主流环境", "通过"), ("旧版 Windows", "2012 版本不兼容")],
        ),
    )
    for file_name, title, supplier, product, version, sections, findings in pdf_specs:
        _write_pdf(
            output_dir / file_name,
            title,
            [
                ("供应商", supplier),
                ("产品", product),
                ("版本", version),
                ("数据性质", "完全合成"),
            ],
            sections,
            findings,
        )
        manifest.append(
            _entry(
                file_name,
                supplier,
                product,
                "TEST_REPORT",
                version,
                "2026-06-20T00:00:00",
            )
        )

    docx_specs = (
        (
            "stellar-atlas-technical-plan-v1.docx",
            "星图数据治理平台技术方案",
            "元数据治理与血缘能力说明",
            "星海数科",
            "星图平台",
            [
                (
                    "独特优势",
                    [
                        "平台将元数据目录、规则版本和影响分析放在同一治理工作台，变更可以追溯到字段级血缘。",
                        "内置质量规则模板支持离线运行，并可按业务域隔离权限。",
                    ],
                ),
                (
                    "部署方式与场景",
                    [
                        "支持私有化单机、三节点高可用和隔离网络部署，适用于采购主数据、指标口径和监管报表治理。"
                    ],
                ),
            ],
            [
                ("字段级血缘", "支持跨源影响分析"),
                ("规则版本", "支持回滚与差异审计"),
                ("离线部署", "支持隔离网络"),
            ],
        ),
        (
            "cloudridge-nimbus-technical-plan-v1.docx",
            "云霄弹性计算服务技术方案",
            "混合云资源交付说明",
            "云岚智算",
            "云霄计算",
            [
                (
                    "核心能力",
                    [
                        "提供弹性资源池、租户配额和成本分摊，支持私有集群与托管节点统一纳管。"
                    ],
                ),
                (
                    "部署边界",
                    ["完全离线区域必须使用定制网关，原生增量同步仅支持可控专线环境。"],
                ),
            ],
            [
                ("弹性扩缩", "分钟级资源调整"),
                ("成本分摊", "支持部门和项目维度"),
                ("离线区域", "需要定制网关"),
            ],
        ),
        (
            "bluevault-shield-security-plan-v1.docx",
            "穹盾数据安全平台能力承诺",
            "安全控制与审计方案",
            "蓝穹安全",
            "穹盾安全",
            [
                (
                    "承诺的安全能力",
                    [
                        "方案承诺字段级脱敏、国密算法加密、基于角色的访问控制和不可篡改审计日志。"
                    ],
                ),
                (
                    "运行模式",
                    [
                        "支持私有化部署，策略引擎在本地运行，不需要将敏感字段发送到外部服务。"
                    ],
                ),
            ],
            [
                ("字段脱敏", "动态与静态脱敏"),
                ("访问控制", "RBAC 与最小权限"),
                ("审计", "不可篡改日志"),
            ],
        ),
    )
    for file_name, title, subtitle, supplier, product, sections, rows in docx_specs:
        _write_docx(
            output_dir / file_name,
            title,
            subtitle,
            [
                ("供应商", supplier),
                ("产品", product),
                ("版本", "1.0"),
                ("数据性质", "完全合成"),
            ],
            sections,
            rows,
        )
        manifest.append(
            _entry(
                file_name,
                supplier,
                product,
                "TECHNICAL_PLAN",
                "1.0",
                "2026-06-10T00:00:00",
            )
        )

    markdown_specs = (
        (
            "meridian-integration-brief.md",
            "经纬联创",
            "明鉴审计",
            "集成优势",
            "提供标准化连接器编排和失败补偿，主要风险是早期版本缺少批量回滚界面。",
        ),
        (
            "cypress-governance-brief.md",
            "柏舟信息",
            "罗盘元数据",
            "治理能力",
            "擅长业务术语协作和轻量目录建设，交付团队规模较小，需要明确关键人员替补。",
        ),
        (
            "wavefront-cloud-brief.md",
            "凌波云服",
            "潮汐云",
            "部署方式",
            "支持托管云和私有节点，适用于边缘数据采集；弱网下日志回传延迟较高。",
        ),
        (
            "bedrock-database-brief.md",
            "磐石数据库",
            "基石数据库",
            "数据库能力",
            "支持多副本一致性和在线扩容，迁移工具对存储过程的自动转换覆盖有限。",
        ),
        (
            "dawnlight-integration-brief.md",
            "启明集成",
            "明鉴审计",
            "交付能力",
            "提供驻场集成和验收编排，主要风险是跨区域项目依赖外部实施伙伴。",
        ),
    )
    for file_name, supplier, product, heading, text in markdown_specs:
        (output_dir / file_name).write_text(
            f"# {heading}\n\n供应商：{supplier}\n\n产品：{product}\n\n## 结论\n\n{text}\n",
            encoding="utf-8",
        )
        manifest.append(
            _entry(
                file_name,
                supplier,
                product,
                "PRODUCT_BRIEF",
                "1.0",
                "2026-05-30T00:00:00",
            )
        )

    text_specs = (
        (
            "evergreen-advisory-notes.txt",
            "常青咨询",
            "供应商治理咨询通过评分校准和证据模板提升评审一致性；不提供软件产品。",
        ),
        (
            "industry-compatibility-notes.txt",
            None,
            "通用兼容性分类包括驱动版本、离线网络、操作系统和存储过程迁移。该材料未绑定具体供应商。",
        ),
    )
    for file_name, note_supplier, note_text in text_specs:
        (output_dir / file_name).write_text(note_text, encoding="utf-8")
        manifest.append(
            _entry(
                file_name,
                note_supplier,
                None,
                "REFERENCE_NOTE",
                "1.0",
                "2026-05-01T00:00:00",
            )
        )

    (output_dir / "document_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return dict(
        Counter(Path(entry["file_name"]).suffix.removeprefix(".") for entry in manifest)
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate deterministic synthetic document samples"
    )
    parser.add_argument("--output", type=Path, default=Path("data/raw"))
    args = parser.parse_args()
    summary = generate_document_samples(args.output)
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()

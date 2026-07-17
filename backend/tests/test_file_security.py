from __future__ import annotations

import pytest

from app.security.files import (
    FileTooLargeError,
    InvalidFileContentError,
    UnsupportedFileTypeError,
    sanitize_filename,
    validate_upload,
)


def test_filename_blocks_path_traversal() -> None:
    assert sanitize_filename("../../secret.pdf") == "secret.pdf"
    assert sanitize_filename(r"..\..\report.docx") == "report.docx"


def test_filename_replaces_unsafe_characters() -> None:
    assert sanitize_filename("评测 报告<>:v2.pdf") == "评测_报告___v2.pdf"


def test_upload_rejects_unsupported_extension() -> None:
    with pytest.raises(UnsupportedFileTypeError):
        validate_upload("payload.exe", b"MZ", "application/octet-stream", 1024)


def test_upload_rejects_oversized_content() -> None:
    with pytest.raises(FileTooLargeError):
        validate_upload("large.txt", b"12345", "text/plain", 4)


def test_upload_rejects_fake_pdf_signature() -> None:
    with pytest.raises(InvalidFileContentError):
        validate_upload("fake.pdf", b"not a pdf", "application/pdf", 1024)


def test_upload_accepts_utf8_text() -> None:
    result = validate_upload("notes.md", "安全能力说明".encode(), "text/markdown", 1024)

    assert result.extension == ".md"
    assert result.safe_name == "notes.md"
    assert len(result.checksum) == 64

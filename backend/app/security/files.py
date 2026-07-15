from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath

ALLOWED_MIME_TYPES: dict[str, set[str]] = {
    ".pdf": {"application/pdf", "application/octet-stream"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
        "application/octet-stream",
    },
    ".csv": {
        "text/csv",
        "text/plain",
        "application/csv",
        "application/vnd.ms-excel",
        "application/octet-stream",
    },
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "application/octet-stream"},
}


class FileSecurityError(ValueError):
    code = "FILE_SECURITY_ERROR"


class UnsupportedFileTypeError(FileSecurityError):
    code = "UNSUPPORTED_FILE_TYPE"


class FileTooLargeError(FileSecurityError):
    code = "FILE_TOO_LARGE"


class InvalidFileContentError(FileSecurityError):
    code = "INVALID_FILE_CONTENT"


@dataclass(frozen=True)
class FileValidation:
    safe_name: str
    extension: str
    size: int
    checksum: str
    content_type: str


def sanitize_filename(filename: str) -> str:
    normalized_path = unicodedata.normalize("NFKC", filename).replace("\\", "/")
    basename = PurePosixPath(normalized_path).name
    basename = re.sub(r"\s+", "_", basename)
    safe_name = re.sub(r"[^\w.\-]", "_", basename, flags=re.UNICODE)
    safe_name = safe_name.lstrip(".")[:255]
    if not safe_name:
        raise InvalidFileContentError("filename does not contain a safe basename")
    stem = safe_name.rsplit(".", maxsplit=1)[0].upper()
    if stem in {"CON", "PRN", "AUX", "NUL", "COM1", "LPT1"}:
        safe_name = f"_{safe_name}"
    return safe_name


def validate_upload(
    filename: str,
    content: bytes,
    content_type: str | None,
    max_size: int,
) -> FileValidation:
    safe_name = sanitize_filename(filename)
    extension = f".{safe_name.rsplit('.', maxsplit=1)[-1].lower()}" if "." in safe_name else ""
    if extension not in ALLOWED_MIME_TYPES:
        raise UnsupportedFileTypeError(f"unsupported file type: {extension or 'none'}")
    if len(content) > max_size:
        raise FileTooLargeError(f"file exceeds {max_size} bytes")
    declared_type = (content_type or "application/octet-stream").split(";", maxsplit=1)[0].strip()
    if declared_type not in ALLOWED_MIME_TYPES[extension]:
        raise InvalidFileContentError(
            f"content type {declared_type} does not match extension {extension}"
        )
    if extension == ".pdf" and not content.startswith(b"%PDF"):
        raise InvalidFileContentError("PDF signature is missing")
    if extension in {".docx", ".xlsx"} and not content.startswith(b"PK"):
        raise InvalidFileContentError("OpenXML ZIP signature is missing")
    if extension in {".csv", ".txt", ".md"}:
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise InvalidFileContentError("text file must be UTF-8 encoded") from error
    return FileValidation(
        safe_name=safe_name,
        extension=extension,
        size=len(content),
        checksum=hashlib.sha256(content).hexdigest(),
        content_type=declared_type,
    )

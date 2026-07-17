from __future__ import annotations

from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.dependencies import ServicesDep, SessionDep
from app.api.errors import ApiError, trace_id_for
from app.domain.models import IngestionJob
from app.ingestion.base import BatchIngestionResult, DocumentMetadata, IngestionInput
from app.ingestion.registry import default_registry
from app.ingestion.service import IngestionService
from app.security.files import (
    FileSecurityError,
    FileTooLargeError,
    InvalidFileContentError,
    UnsupportedFileTypeError,
    validate_upload,
)

router = APIRouter(tags=["ingestion"])


@router.post("/ingestions", response_model=BatchIngestionResult, status_code=201)
async def create_ingestion(
    request: Request,
    file: Annotated[list[UploadFile], File(description="One or more supported files")],
    services: ServicesDep,
    session: SessionDep,
    supplier_name: Annotated[str | None, Form()] = None,
    product_name: Annotated[str | None, Form()] = None,
    document_type: Annotated[str, Form()] = "OTHER",
    document_version: Annotated[str, Form()] = "1.0",
    data_time: Annotated[datetime | None, Form()] = None,
    access_tags: Annotated[str, Form()] = "public-demo",
    business_domain: Annotated[str, Form()] = "procurement",
) -> BatchIngestionResult:
    if not file:
        raise ApiError(422, "VALIDATION_ERROR", "至少需要上传一个文件。")
    prepared: list[tuple[UploadFile, bytes, str]] = []
    for upload in file:
        content = await upload.read(services.settings.max_upload_bytes + 1)
        try:
            validation = validate_upload(
                upload.filename or "upload",
                content,
                upload.content_type,
                services.settings.max_upload_bytes,
            )
        except FileSecurityError as error:
            raise _file_error(error) from error
        prepared.append((upload, content, validation.safe_name))

    staging = (services.settings.data_dir / "staging" / trace_id_for(request)).resolve()
    staging.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    try:
        for index, (_upload, content, safe_name) in enumerate(prepared):
            slot = (staging / f"{index:03d}").resolve()
            if staging not in slot.parents:
                raise ApiError(400, "INVALID_FILE_PATH", "上传文件名未通过安全校验。")
            slot.mkdir(parents=True, exist_ok=True)
            path = (slot / safe_name).resolve()
            if slot not in path.parents:
                raise ApiError(400, "INVALID_FILE_PATH", "上传文件名未通过安全校验。")
            path.write_bytes(content)
            paths.append(path)
        tags = [value.strip() for value in access_tags.split(",") if value.strip()]
        metadata = DocumentMetadata(
            supplier_name=supplier_name,
            product_name=product_name,
            document_type=document_type,
            document_version=document_version,
            data_time=data_time,
            access_tags=tags or ["public-demo"],
            business_domain=business_domain,
        )
        inputs = [
            IngestionInput(
                path=path,
                metadata=metadata,
                content_type=upload.content_type,
            )
            for (upload, _content, _safe_name), path in zip(prepared, paths, strict=True)
        ]
        service = IngestionService(
            session,
            default_registry(),
            services.normalizer,
            services.settings.data_dir / "uploads",
            services.settings.max_upload_bytes,
        )
        return service.ingest_files(inputs)
    finally:
        for path in paths:
            path.unlink(missing_ok=True)
            with suppress(OSError):
                path.parent.rmdir()
        with suppress(OSError):
            staging.rmdir()


@router.get("/ingestions")
def list_ingestions(session: SessionDep) -> dict[str, list[dict[str, object]]]:
    jobs = session.scalars(select(IngestionJob).order_by(IngestionJob.created_at.desc())).all()
    return {"items": [_job_summary(job) for job in jobs]}


@router.get("/ingestions/{ingestion_id}")
def ingestion_status(ingestion_id: str, session: SessionDep) -> dict[str, object]:
    job = session.scalar(
        select(IngestionJob)
        .options(selectinload(IngestionJob.files))
        .where(IngestionJob.id == ingestion_id)
    )
    if job is None:
        raise ApiError(404, "INGESTION_NOT_FOUND", "未找到指定摄取任务。")
    result = _job_summary(job)
    result["files"] = [
        {
            "file_name": item.file_name,
            "status": item.status,
            "document_id": item.document_id,
            "preview": item.preview or "",
            "error_code": item.error_code,
            "error_message": item.error_message,
        }
        for item in job.files
    ]
    return result


def _file_error(error: FileSecurityError) -> ApiError:
    if isinstance(error, UnsupportedFileTypeError):
        status = 415
    elif isinstance(error, FileTooLargeError):
        status = 413
    elif isinstance(error, InvalidFileContentError):
        status = 400
    else:
        status = 400
    return ApiError(status, error.code, str(error), {})


def _job_summary(job: IngestionJob) -> dict[str, object]:
    return {
        "ingestion_id": job.id,
        "status": job.status,
        "total_files": job.total_files,
        "succeeded_files": job.succeeded_files,
        "failed_files": job.failed_files,
        "created_at": job.created_at,
        "completed_at": job.completed_at,
    }

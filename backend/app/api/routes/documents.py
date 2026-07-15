from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.dependencies import SessionDep
from app.api.errors import ApiError
from app.domain.models import Document, DocumentChunk

router = APIRouter(tags=["documents"])


@router.get("/documents")
def list_documents(
    session: SessionDep,
    supplier_id: str | None = None,
    product_id: str | None = None,
) -> dict[str, list[dict[str, object]]]:
    statement = select(Document).options(selectinload(Document.chunks))
    if supplier_id is not None:
        statement = statement.where(Document.supplier_id == supplier_id)
    if product_id is not None:
        statement = statement.where(Document.product_id == product_id)
    documents = session.scalars(statement.order_by(Document.file_name)).all()
    return {
        "items": [
            {
                "id": document.id,
                "file_name": document.file_name,
                "file_type": document.file_type,
                "document_type": document.document_type,
                "version": document.version,
                "supplier_id": document.supplier_id,
                "product_id": document.product_id,
                "ingestion_id": document.ingestion_id,
                "parse_quality": document.parse_quality,
                "chunk_count": len(document.chunks),
                "created_at": document.created_at,
            }
            for document in documents
        ]
    }


@router.get("/documents/{document_id}/chunks")
def document_chunks(document_id: str, session: SessionDep) -> dict[str, list[dict[str, object]]]:
    if session.get(Document, document_id) is None:
        raise ApiError(404, "DOCUMENT_NOT_FOUND", "未找到指定文档。")
    chunks = session.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_id)
    ).all()
    return {
        "items": [
            {
                "chunk_id": chunk.chunk_id,
                "text": chunk.text,
                "title": chunk.title,
                "section_path": chunk.section_path,
                "table_content": chunk.table_content,
                "page_number": chunk.page_number,
                "sheet_name": chunk.sheet_name,
                "source_location": chunk.source_location,
                "supplier_id": chunk.supplier_id,
                "product_id": chunk.product_id,
                "access_tags": chunk.access_tags,
                "parse_quality": chunk.parse_quality,
            }
            for chunk in chunks
        ]
    }

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import Database
from app.domain.contracts import RetrievedChunk
from app.domain.models import Document, DocumentChunk, Supplier
from app.generation.extractive import ExtractiveAnswerGenerator
from app.normalization.rules import RuleCatalog
from app.normalization.service import Normalizer
from app.orchestration.router import QueryRouter
from app.orchestration.service import QueryOrchestrator
from app.retrieval.service import HybridRetriever, RetrievalConfig
from app.semantic_layer.catalog import SemanticCatalog
from app.structured_query.compiler import SafeSQLCompiler
from app.structured_query.executor import ReadOnlyExecutor
from app.structured_query.parser import LocalSemanticParser


@dataclass(frozen=True)
class AppServices:
    settings: Settings
    database: Database
    semantic_catalog: SemanticCatalog
    normalization_catalog: RuleCatalog
    retrieval_config: RetrievalConfig

    @property
    def normalizer(self) -> Normalizer:
        return Normalizer(self.normalization_catalog)

    def retrieved_chunks(self, session: Session) -> list[RetrievedChunk]:
        rows = session.execute(
            select(DocumentChunk, Document)
            .join(Document, DocumentChunk.document_id == Document.id)
            .order_by(DocumentChunk.chunk_id)
        ).all()
        supplier_names = {
            supplier.id: supplier.canonical_name for supplier in session.scalars(select(Supplier))
        }
        chunks: list[RetrievedChunk] = []
        for chunk, document in rows:
            metadata: dict[str, Any] = {
                **chunk.metadata_json,
                "file_name": document.file_name,
                "source_location": chunk.source_location,
                "supplier_id": chunk.supplier_id,
                "product_id": chunk.product_id,
                "supplier_name": supplier_names.get(chunk.supplier_id or ""),
                "title": chunk.title,
                "section": " / ".join(chunk.section_path),
                "page_number": chunk.page_number,
                "sheet_name": chunk.sheet_name,
                "document_type": document.document_type,
                "version": document.version,
                "access_tags": chunk.access_tags,
                "parse_quality": chunk.parse_quality,
            }
            chunks.append(
                RetrievedChunk(
                    chunk_id=chunk.chunk_id,
                    document_id=document.id,
                    text=chunk.text,
                    score=0,
                    metadata=metadata,
                )
            )
        return chunks

    def retriever(self, session: Session) -> HybridRetriever:
        return HybridRetriever.from_config(
            self.retrieved_chunks(session),
            self.retrieval_config,
        )

    def orchestrator(self, session: Session) -> QueryOrchestrator:
        return QueryOrchestrator(
            router=QueryRouter(),
            parser=LocalSemanticParser(self.semantic_catalog, self.normalizer),
            compiler=SafeSQLCompiler(
                self.semantic_catalog,
                max_limit=self.settings.max_result_rows,
            ),
            executor=ReadOnlyExecutor(
                self.database.engine,
                max_rows=self.settings.max_result_rows,
                timeout_ms=self.settings.query_timeout_ms,
            ),
            retriever=self.retriever(session),
            generator=ExtractiveAnswerGenerator(),
            semantic_catalog=self.semantic_catalog,
            retrieval_top_k=self.settings.retrieval_top_k,
        )


def get_services(request: Request) -> AppServices:
    services: AppServices = request.app.state.services
    return services


def get_session(
    services: Annotated[AppServices, Depends(get_services)],
) -> Iterator[Session]:
    with services.database.session() as session:
        yield session


ServicesDep = Annotated[AppServices, Depends(get_services)]
SessionDep = Annotated[Session, Depends(get_session)]

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session

from app.domain.contracts import QueryMode, RetrievedChunk
from app.domain.models import Base, Document, DocumentChunk, Supplier
from app.evaluation.metrics import (
    AnswerMetrics,
    RetrievalMetrics,
    answer_metrics,
    retrieval_metrics,
)
from app.generation.extractive import ExtractiveAnswerGenerator
from app.ingestion.base import DocumentMetadata, IngestionInput
from app.ingestion.registry import default_registry
from app.ingestion.service import IngestionService
from app.normalization.rules import RuleCatalog
from app.normalization.service import Normalizer
from app.orchestration.router import QueryRouter
from app.orchestration.service import QueryOrchestrator
from app.retrieval.rerank import DeterministicReranker
from app.retrieval.service import HybridRetriever, RetrievalConfig
from app.semantic_layer.catalog import SemanticCatalog
from app.storage.seed import seed_business_data
from app.structured_query.compiler import SafeSQLCompiler
from app.structured_query.executor import ReadOnlyExecutor
from app.structured_query.parser import LocalSemanticParser

EvaluationStrategy = Literal["bm25", "hybrid"]


class GoldenCase(BaseModel):
    id: str
    category: str
    question: str
    expected_route: QueryMode
    expected_mode: QueryMode
    expected_keywords: list[str] = Field(default_factory=list)
    relevant_chunk_ids: list[str] = Field(default_factory=list)
    should_refuse: bool = False


class EvaluationCaseResult(BaseModel):
    id: str
    category: str
    question: str
    expected_route: QueryMode
    actual_route: QueryMode
    expected_mode: QueryMode
    actual_mode: QueryMode
    answer: str
    retrieved_chunk_ids: list[str]
    relevant_chunk_ids: list[str]
    citation_chunk_ids: list[str]
    generated_sql: str | None
    retrieval: RetrievalMetrics
    answer_metrics: AnswerMetrics
    passed: bool


class AggregateMetrics(BaseModel):
    mrr: float
    recall_at_k: float
    precision_at_1: float
    evidence_hit_rate: float
    false_recall_rate: float
    answer_keyword_recall: float
    answer_correctness: float
    citation_precision: float
    citation_coverage: float
    refusal_accuracy: float
    sql_safety: float
    sql_execution_success: float
    router_accuracy: float
    mode_accuracy: float
    case_pass_rate: float


class EvaluationRun(BaseModel):
    dataset_hash: str
    seed: int
    strategy: EvaluationStrategy
    configuration: dict[str, Any]
    aggregate: AggregateMetrics
    cases: list[EvaluationCaseResult]


class _NoOpReranker:
    def score(self, _query: str, _chunk: RetrievedChunk) -> float:
        return 0.0


class EvaluationRunner:
    def __init__(self, repository_root: Path, dataset_path: Path) -> None:
        self.repository_root = repository_root.resolve()
        self.dataset_path = dataset_path.resolve()

    @classmethod
    def from_repository(cls, repository_root: Path) -> EvaluationRunner:
        return cls(repository_root, repository_root / "data" / "eval" / "golden_dataset.json")

    def load_cases(self) -> list[GoldenCase]:
        raw = self._load_dataset()
        return [GoldenCase.model_validate(case) for case in raw["cases"]]

    def run(self, strategy: EvaluationStrategy) -> EvaluationRun:
        if strategy not in {"bm25", "hybrid"}:
            raise ValueError(f"unsupported evaluation strategy: {strategy}")
        dataset = self._load_dataset()
        cases = [GoldenCase.model_validate(case) for case in dataset["cases"]]
        seed = int(dataset["seed"])
        top_k = int(dataset["top_k"])
        with TemporaryDirectory(prefix="dataos-eval-") as temporary_directory:
            engine, chunks, corpus_hash, document_count = self._build_corpus(
                Path(temporary_directory)
            )
            try:
                orchestrator, router, retrieval_config = self._build_orchestrator(
                    engine,
                    chunks,
                    strategy,
                    top_k,
                )
                results = [self._evaluate_case(case, router, orchestrator, top_k) for case in cases]
            finally:
                engine.dispose()

        components = (
            ["bm25"]
            if strategy == "bm25"
            else ["bm25", "hash-vector", "rrf", "deterministic-reranker"]
        )
        return EvaluationRun(
            dataset_hash=self._dataset_hash(dataset),
            seed=seed,
            strategy=strategy,
            configuration={
                "top_k": top_k,
                "min_score": retrieval_config.min_score,
                "corpus_documents": document_count,
                "corpus_chunks": len(chunks),
                "corpus_hash": corpus_hash,
                "retrieval_components": components,
                "semantic_catalog_version": "1.0",
                "normalization_catalog_version": "1.0",
            },
            aggregate=self._aggregate(results),
            cases=results,
        )

    def _load_dataset(self) -> dict[str, Any]:
        raw = json.loads(self.dataset_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not isinstance(raw.get("cases"), list):
            raise ValueError("golden dataset must contain a cases list")
        return raw

    def _build_corpus(
        self,
        temporary_directory: Path,
    ) -> tuple[Engine, list[RetrievedChunk], str, int]:
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(engine)
        raw_dir = self.repository_root / "data" / "raw"
        manifest = json.loads((raw_dir / "document_manifest.json").read_text(encoding="utf-8"))
        normalization_catalog = RuleCatalog.from_yaml(
            self.repository_root / "configs" / "normalization.yml"
        )
        with Session(engine) as session:
            seed_business_data(session)
            service = IngestionService(
                session,
                default_registry(),
                Normalizer(normalization_catalog),
                temporary_directory / "uploads",
            )
            ingestion = service.ingest_files(
                [
                    IngestionInput(
                        path=raw_dir / entry["file_name"],
                        metadata=DocumentMetadata(**entry["metadata"]),
                    )
                    for entry in manifest
                ]
            )
            if ingestion.failed_files:
                failures = [
                    file.model_dump(mode="json")
                    for file in ingestion.files
                    if file.status == "FAILED"
                ]
                raise RuntimeError(f"evaluation corpus ingestion failed: {failures}")
            chunks = self._retrieved_chunks(session)
            document_count = session.scalar(select(func.count(Document.id))) or 0
        corpus_hash = hashlib.sha256(
            json.dumps(
                [(chunk.chunk_id, chunk.text, chunk.metadata) for chunk in chunks],
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        return engine, chunks, corpus_hash, document_count

    @staticmethod
    def _retrieved_chunks(session: Session) -> list[RetrievedChunk]:
        supplier_names = {
            supplier.id: supplier.canonical_name for supplier in session.scalars(select(Supplier))
        }
        rows = session.execute(
            select(DocumentChunk, Document)
            .join(Document, DocumentChunk.document_id == Document.id)
            .order_by(DocumentChunk.chunk_id)
        ).all()
        return [
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                document_id=document.id,
                text=chunk.text,
                score=0,
                metadata={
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
                },
            )
            for chunk, document in rows
        ]

    def _build_orchestrator(
        self,
        engine: Engine,
        chunks: Sequence[RetrievedChunk],
        strategy: EvaluationStrategy,
        top_k: int,
    ) -> tuple[QueryOrchestrator, QueryRouter, RetrievalConfig]:
        semantic_catalog = SemanticCatalog.from_yaml(
            self.repository_root / "configs" / "semantic_layer.yml"
        )
        normalization_catalog = RuleCatalog.from_yaml(
            self.repository_root / "configs" / "normalization.yml"
        )
        retrieval_config = RetrievalConfig.from_yaml(
            self.repository_root / "configs" / "retrieval.yml"
        )
        reranker = _NoOpReranker() if strategy == "bm25" else DeterministicReranker()
        retriever = HybridRetriever.from_config(chunks, retrieval_config, reranker=reranker)
        router = QueryRouter()
        orchestrator = QueryOrchestrator(
            router=router,
            parser=LocalSemanticParser(
                semantic_catalog,
                Normalizer(normalization_catalog),
            ),
            compiler=SafeSQLCompiler(semantic_catalog),
            executor=ReadOnlyExecutor(engine),
            retriever=retriever,
            generator=ExtractiveAnswerGenerator(),
            semantic_catalog=semantic_catalog,
            retrieval_top_k=top_k,
            retrieval_strategy=strategy,
        )
        return orchestrator, router, retrieval_config

    @staticmethod
    def _evaluate_case(
        case: GoldenCase,
        router: QueryRouter,
        orchestrator: QueryOrchestrator,
        top_k: int,
    ) -> EvaluationCaseResult:
        actual_route = router.route(case.question).mode
        response = orchestrator.query(case.question)
        retrieved_ids = [hit.chunk_id for hit in response.retrieved_chunks]
        relevant_ids = set(case.relevant_chunk_ids)
        retrieval = retrieval_metrics(retrieved_ids, relevant_ids, k=top_k)
        citation_ids = [citation.chunk_id for citation in response.citations]
        expects_sql = case.expected_route in {QueryMode.STRUCTURED, QueryMode.HYBRID}
        answer = answer_metrics(
            answer=response.answer,
            expected_keywords=case.expected_keywords,
            citation_ids=citation_ids,
            relevant_chunk_ids=relevant_ids,
            expected_refusal=case.should_refuse,
            actual_refusal=response.query_mode is QueryMode.NO_ANSWER,
            generated_sql=response.generated_sql,
            expects_sql=expects_sql,
            actual_route=actual_route,
            expected_route=case.expected_route,
            actual_mode=response.query_mode,
            expected_mode=case.expected_mode,
            structured_result_present=response.structured_result is not None,
        )
        passed = all(
            (
                answer.router_accuracy == 1,
                answer.mode_accuracy == 1,
                answer.refusal_accuracy == 1,
                answer.sql_safety == 1,
                answer.sql_execution_success == 1,
                answer.answer_keyword_recall == 1,
                answer.answer_correctness == 1,
                answer.citation_precision == 1,
                answer.citation_coverage == 1,
                retrieval.false_recall == 0,
            )
        )
        return EvaluationCaseResult(
            id=case.id,
            category=case.category,
            question=case.question,
            expected_route=case.expected_route,
            actual_route=actual_route,
            expected_mode=case.expected_mode,
            actual_mode=response.query_mode,
            answer=response.answer,
            retrieved_chunk_ids=retrieved_ids,
            relevant_chunk_ids=case.relevant_chunk_ids,
            citation_chunk_ids=citation_ids,
            generated_sql=response.generated_sql,
            retrieval=retrieval,
            answer_metrics=answer,
            passed=passed,
        )

    @staticmethod
    def _aggregate(results: Sequence[EvaluationCaseResult]) -> AggregateMetrics:
        retrieval_cases = [result for result in results if result.relevant_chunk_ids]
        refusal_cases = [
            result for result in results if result.expected_mode is QueryMode.NO_ANSWER
        ]
        return AggregateMetrics(
            mrr=_mean([result.retrieval.mrr for result in retrieval_cases]),
            recall_at_k=_mean([result.retrieval.recall_at_k for result in retrieval_cases]),
            precision_at_1=_mean([result.retrieval.precision_at_1 for result in retrieval_cases]),
            evidence_hit_rate=_mean([result.retrieval.evidence_hit for result in retrieval_cases]),
            false_recall_rate=_mean([result.retrieval.false_recall for result in refusal_cases]),
            answer_keyword_recall=_mean(
                [result.answer_metrics.answer_keyword_recall for result in results]
            ),
            answer_correctness=_mean(
                [result.answer_metrics.answer_correctness for result in results]
            ),
            citation_precision=_mean(
                [result.answer_metrics.citation_precision for result in results]
            ),
            citation_coverage=_mean(
                [result.answer_metrics.citation_coverage for result in results]
            ),
            refusal_accuracy=_mean([result.answer_metrics.refusal_accuracy for result in results]),
            sql_safety=_mean([result.answer_metrics.sql_safety for result in results]),
            sql_execution_success=_mean(
                [result.answer_metrics.sql_execution_success for result in results]
            ),
            router_accuracy=_mean([result.answer_metrics.router_accuracy for result in results]),
            mode_accuracy=_mean([result.answer_metrics.mode_accuracy for result in results]),
            case_pass_rate=_mean([float(result.passed) for result in results]),
        )

    @staticmethod
    def _dataset_hash(dataset: dict[str, Any]) -> str:
        return hashlib.sha256(
            json.dumps(
                dataset,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 1.0

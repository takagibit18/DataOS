from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml

from app.domain.contracts import RetrievedChunk
from app.retrieval.bm25 import BM25Index
from app.retrieval.focus import strict_focus_markers
from app.retrieval.fusion import RankedItem, rrf_fuse
from app.retrieval.rerank import DeterministicReranker, Reranker
from app.retrieval.vector import HashVectorIndex

RetrievalStrategy = Literal["bm25", "vector", "hybrid"]


@dataclass(frozen=True)
class RetrievalConfig:
    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    vector_dimensions: int = 256
    rrf_k: int = 60
    candidate_pool: int = 20
    top_k: int = 5
    min_score: float = 0.05

    @classmethod
    def from_yaml(cls, path: Path) -> RetrievalConfig:
        with path.open("r", encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
        if not isinstance(raw, dict):
            raise ValueError("retrieval config must be a mapping")
        return cls(
            bm25_k1=float(raw["bm25"]["k1"]),
            bm25_b=float(raw["bm25"]["b"]),
            vector_dimensions=int(raw["vector"]["dimensions"]),
            rrf_k=int(raw["fusion"]["rrf_k"]),
            candidate_pool=int(raw["candidate_pool"]),
            top_k=int(raw["top_k"]),
            min_score=float(raw["min_score"]),
        )


class MetadataFilter:
    def __init__(self, filters: Mapping[str, Any] | None = None) -> None:
        self.filters = dict(filters or {})

    def matches(self, chunk: RetrievedChunk) -> bool:
        for field, expected in self.filters.items():
            actual = self._value(chunk, field)
            if not self._matches_value(actual, expected):
                return False
        return True

    @staticmethod
    def _value(chunk: RetrievedChunk, field: str) -> Any:
        if field == "chunk_id":
            return chunk.chunk_id
        if field == "document_id":
            return chunk.document_id
        return chunk.metadata.get(field)

    @staticmethod
    def _matches_value(actual: Any, expected: Any) -> bool:
        expected_is_collection = isinstance(expected, Collection) and not isinstance(
            expected, (str, bytes, Mapping)
        )
        actual_is_collection = isinstance(actual, Collection) and not isinstance(
            actual, (str, bytes, Mapping)
        )
        if expected_is_collection:
            expected_values = set(expected)
            if actual_is_collection:
                return bool(expected_values.intersection(actual))
            return actual in expected_values
        if actual_is_collection:
            return expected in actual
        return actual == expected


class HybridRetriever:
    def __init__(
        self,
        chunks: Sequence[RetrievedChunk],
        *,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
        vector_dimensions: int = 256,
        rrf_k: int = 60,
        candidate_pool: int = 20,
        min_score: float = 0.05,
        reranker: Reranker | None = None,
    ) -> None:
        self.chunks = {chunk.chunk_id: chunk for chunk in chunks}
        self.bm25 = BM25Index(chunks, k1=bm25_k1, b=bm25_b)
        self.vector = HashVectorIndex(chunks, dimensions=vector_dimensions)
        self.rrf_k = rrf_k
        self.candidate_pool = candidate_pool
        self.min_score = min_score
        self.reranker = reranker or DeterministicReranker()

    @classmethod
    def from_config(
        cls,
        chunks: Sequence[RetrievedChunk],
        config: RetrievalConfig,
        *,
        reranker: Reranker | None = None,
    ) -> HybridRetriever:
        return cls(
            chunks,
            bm25_k1=config.bm25_k1,
            bm25_b=config.bm25_b,
            vector_dimensions=config.vector_dimensions,
            rrf_k=config.rrf_k,
            candidate_pool=config.candidate_pool,
            min_score=config.min_score,
            reranker=reranker,
        )

    def search(
        self,
        query: str,
        filters: Mapping[str, Any] | None = None,
        strategy: RetrievalStrategy | str = "hybrid",
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        if strategy not in {"bm25", "vector", "hybrid"}:
            raise ValueError(f"unsupported retrieval strategy: {strategy}")
        if top_k < 1:
            return []
        metadata_filter = MetadataFilter(filters)
        candidate_ids = {
            chunk_id for chunk_id, chunk in self.chunks.items() if metadata_filter.matches(chunk)
        }
        question_focus = strict_focus_markers(query)
        if question_focus:
            candidate_ids = {
                chunk_id
                for chunk_id in candidate_ids
                if any(
                    marker
                    in f"{self.chunks[chunk_id].metadata.get('title', '')} "
                    f"{self.chunks[chunk_id].text}"
                    for marker in question_focus
                )
            }
        if not candidate_ids:
            return []

        pool = max(top_k, self.candidate_pool)
        bm25_ranking = self.bm25.search(query, top_k=pool, candidate_ids=candidate_ids)
        vector_ranking = self.vector.search(query, top_k=pool, candidate_ids=candidate_ids)
        bm25_scores = self._normalize(bm25_ranking)
        vector_scores = self._normalize(vector_ranking)

        if strategy == "bm25":
            ranking = bm25_ranking
            base_scores = bm25_scores
            rrf_scores: dict[str, float] = {}
        elif strategy == "vector":
            ranking = vector_ranking
            base_scores = vector_scores
            rrf_scores = {}
        else:
            ranking = rrf_fuse([bm25_ranking, vector_ranking], k=self.rrf_k)
            rrf_scores = {item.chunk_id: item.score for item in ranking}
            base_scores = self._normalize(ranking)

        hits: list[RetrievedChunk] = []
        for item in ranking:
            chunk = self.chunks[item.chunk_id]
            rerank_score = self.reranker.score(query, chunk)
            final_score = 0.85 * base_scores[item.chunk_id] + rerank_score
            if final_score < self.min_score:
                continue
            breakdown = {
                "bm25": bm25_scores.get(item.chunk_id, 0.0),
                "vector": vector_scores.get(item.chunk_id, 0.0),
                "rrf": rrf_scores.get(item.chunk_id, 0.0),
                "rerank": rerank_score,
                "final": final_score,
            }
            hits.append(
                chunk.model_copy(update={"score": final_score, "score_breakdown": breakdown})
            )
        return sorted(hits, key=lambda hit: (-hit.score, hit.chunk_id))[:top_k]

    @staticmethod
    def _normalize(ranking: Sequence[RankedItem]) -> dict[str, float]:
        if not ranking:
            return {}
        maximum = max(item.score for item in ranking)
        return {
            item.chunk_id: item.score / maximum if maximum else 0.0 for item in ranking
        }

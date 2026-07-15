from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence

from app.domain.contracts import RetrievedChunk
from app.retrieval.fusion import RankedItem
from app.retrieval.tokenize import tokenize


class BM25Index:
    """Small deterministic in-memory BM25 index for offline demonstrations."""

    def __init__(
        self,
        chunks: Sequence[RetrievedChunk],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("invalid BM25 parameters")
        self.k1 = k1
        self.b = b
        self.term_frequencies: dict[str, Counter[str]] = {}
        self.document_lengths: dict[str, int] = {}
        self.document_frequencies: Counter[str] = Counter()
        for chunk in chunks:
            tokens = tokenize(chunk.text)
            frequencies = Counter(tokens)
            self.term_frequencies[chunk.chunk_id] = frequencies
            self.document_lengths[chunk.chunk_id] = len(tokens)
            self.document_frequencies.update(frequencies.keys())
        self.document_count = len(self.term_frequencies)
        self.average_length = (
            sum(self.document_lengths.values()) / self.document_count
            if self.document_count
            else 0
        )

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        candidate_ids: Iterable[str] | None = None,
    ) -> list[RankedItem]:
        if top_k < 1:
            return []
        query_terms = set(tokenize(query))
        if not query_terms or not self.document_count:
            return []
        allowed = set(candidate_ids) if candidate_ids is not None else None
        scores: list[RankedItem] = []
        for chunk_id, frequencies in self.term_frequencies.items():
            if allowed is not None and chunk_id not in allowed:
                continue
            score = sum(self._term_score(term, frequencies, chunk_id) for term in query_terms)
            if score > 0:
                scores.append(RankedItem(chunk_id=chunk_id, score=score))
        return sorted(scores, key=lambda item: (-item.score, item.chunk_id))[:top_k]

    def _term_score(
        self,
        term: str,
        frequencies: Counter[str],
        chunk_id: str,
    ) -> float:
        frequency = frequencies.get(term, 0)
        if frequency == 0:
            return 0
        document_frequency = self.document_frequencies[term]
        inverse_document_frequency = math.log(
            1 + (self.document_count - document_frequency + 0.5) / (document_frequency + 0.5)
        )
        length = self.document_lengths[chunk_id]
        length_ratio = length / self.average_length if self.average_length else 0
        denominator = frequency + self.k1 * (1 - self.b + self.b * length_ratio)
        return inverse_document_frequency * frequency * (self.k1 + 1) / denominator

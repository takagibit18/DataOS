from __future__ import annotations

import hashlib
import math
from collections import Counter
from collections.abc import Iterable, Sequence

from app.domain.contracts import RetrievedChunk
from app.retrieval.fusion import RankedItem
from app.retrieval.tokenize import tokenize


class HashVectorIndex:
    """Dependency-free signed feature-hashing cosine index."""

    def __init__(self, chunks: Sequence[RetrievedChunk], *, dimensions: int = 256) -> None:
        if dimensions < 16:
            raise ValueError("vector dimensions must be at least 16")
        self.dimensions = dimensions
        self.tokens: dict[str, frozenset[str]] = {}
        self.vectors: dict[str, tuple[float, ...]] = {}
        for chunk in chunks:
            tokens = tokenize(chunk.text)
            self.tokens[chunk.chunk_id] = frozenset(tokens)
            self.vectors[chunk.chunk_id] = self._vectorize(tokens)

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        candidate_ids: Iterable[str] | None = None,
    ) -> list[RankedItem]:
        if top_k < 1:
            return []
        query_tokens = tokenize(query)
        query_terms = frozenset(query_tokens)
        if not query_terms:
            return []
        query_vector = self._vectorize(query_tokens)
        allowed = set(candidate_ids) if candidate_ids is not None else None
        ranking: list[RankedItem] = []
        for chunk_id, vector in self.vectors.items():
            if allowed is not None and chunk_id not in allowed:
                continue
            # Feature hashing can collide; requiring one real token overlap avoids false recall.
            if query_terms.isdisjoint(self.tokens[chunk_id]):
                continue
            score = sum(left * right for left, right in zip(query_vector, vector, strict=True))
            if score > 0:
                ranking.append(RankedItem(chunk_id=chunk_id, score=score))
        return sorted(ranking, key=lambda item: (-item.score, item.chunk_id))[:top_k]

    def _vectorize(self, tokens: Sequence[str]) -> tuple[float, ...]:
        values = [0.0] * self.dimensions
        for token, frequency in Counter(tokens).items():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] & 1 else -1.0
            values[bucket] += sign * (1 + math.log(frequency))
        norm = math.sqrt(sum(value * value for value in values))
        if norm:
            values = [value / norm for value in values]
        return tuple(values)

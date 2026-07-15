from __future__ import annotations

from typing import Protocol

from app.domain.contracts import RetrievedChunk
from app.retrieval.tokenize import tokenize


class Reranker(Protocol):
    def score(self, query: str, chunk: RetrievedChunk) -> float:
        """Return a deterministic non-negative relevance bonus."""


class DeterministicReranker:
    """Reward exact, title, entity and risk-language overlap without a model."""

    risk_terms = ("风险", "短板", "问题", "兼容", "延迟", "安全", "整改")

    def score(self, query: str, chunk: RetrievedChunk) -> float:
        title = str(chunk.metadata.get("title", ""))
        combined = f"{title} {chunk.text}".casefold()
        normalized_query = query.casefold().strip()
        query_tokens = set(tokenize(query))
        title_tokens = set(tokenize(title))
        bonus = 0.0
        if normalized_query and normalized_query in combined:
            bonus += 0.15
        if query_tokens:
            bonus += 0.12 * len(query_tokens & title_tokens) / len(query_tokens)
        bonus += 0.06 * sum(
            1 for term in self.risk_terms if term in query and term in combined
        )
        for field in ("supplier_name", "product_name"):
            entity = str(chunk.metadata.get(field, "")).casefold().strip()
            if entity and entity in normalized_query:
                bonus += 0.12
        return min(bonus, 0.6)

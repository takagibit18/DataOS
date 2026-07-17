from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class RankedItem:
    chunk_id: str
    score: float


def rrf_fuse(
    rankings: Sequence[Sequence[RankedItem]],
    *,
    k: int = 60,
) -> list[RankedItem]:
    """Fuse ranked lists with deterministic reciprocal-rank fusion."""

    if k < 1:
        raise ValueError("RRF k must be positive")
    scores: dict[str, float] = {}
    for ranking in rankings:
        seen: set[str] = set()
        for rank, item in enumerate(ranking, start=1):
            if item.chunk_id in seen:
                continue
            seen.add(item.chunk_id)
            scores[item.chunk_id] = scores.get(item.chunk_id, 0) + 1 / (k + rank)
    return _rank(scores.items())


def _rank(items: Iterable[tuple[str, float]]) -> list[RankedItem]:
    return [
        RankedItem(chunk_id=chunk_id, score=score)
        for chunk_id, score in sorted(items, key=lambda item: (-item[1], item[0]))
        if score > 0
    ]

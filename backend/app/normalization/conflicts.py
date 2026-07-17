from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SourceCandidate:
    raw_value: str
    standard_value: str
    source_id: str
    updated_at: datetime
    priority: int
    completeness: float = 1.0


@dataclass(frozen=True)
class ConflictDecision:
    candidates: list[SourceCandidate]
    adopted_value: str
    adopted_source_id: str
    adopted_reason: str
    conflicted: bool


class ConflictResolver:
    def resolve(self, candidates: list[SourceCandidate]) -> ConflictDecision:
        if not candidates:
            raise ValueError("at least one candidate is required")

        ranked = sorted(
            candidates,
            key=lambda item: (item.priority, item.updated_at, item.completeness, item.source_id),
            reverse=True,
        )
        adopted = ranked[0]
        distinct_values = {candidate.standard_value for candidate in candidates}
        conflicted = len(distinct_values) > 1

        if not conflicted:
            reason = "same_standard_value"
        else:
            next_candidate = ranked[1]
            if adopted.priority > next_candidate.priority:
                reason = "higher_source_priority"
            elif adopted.updated_at > next_candidate.updated_at:
                reason = "newer_source_update"
            elif adopted.completeness > next_candidate.completeness:
                reason = "more_complete_value"
            else:
                reason = "deterministic_source_order"

        return ConflictDecision(
            candidates=candidates,
            adopted_value=adopted.standard_value,
            adopted_source_id=adopted.source_id,
            adopted_reason=reason,
            conflicted=conflicted,
        )

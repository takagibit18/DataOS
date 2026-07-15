from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.domain.contracts import Citation, RetrievedChunk
from app.generation.citations import validate_citations
from app.generation.providers import GeneratedAnswer
from app.retrieval.focus import focus_markers
from app.retrieval.tokenize import tokenize
from app.security.prompt import sanitize_evidence

_SENTENCE = re.compile(r"[^。！？!?\r\n]+[。！？!?]?")


@dataclass(frozen=True)
class _Candidate:
    relevance: float
    hit: RetrievedChunk
    sentence: str


class ExtractiveAnswerGenerator:
    """Select the most relevant safe evidence sentences and cite every one."""

    refusal = "现有文档中没有足够证据回答该问题。"
    def __init__(self, *, max_citations: int = 3, relative_threshold: float = 0.65) -> None:
        self.max_citations = max_citations
        self.relative_threshold = relative_threshold

    def generate(
        self,
        question: str,
        hits: Sequence[RetrievedChunk],
    ) -> GeneratedAnswer:
        if not hits:
            return self._refusal("检索未返回满足阈值的证据。")

        question_tokens = set(tokenize(question))
        question_focus = focus_markers(question)
        candidates: list[_Candidate] = []
        removed_count = 0
        for hit in hits:
            sanitized = sanitize_evidence(hit.text)
            removed_count += len(sanitized.removed_segments)
            entity_tokens = self._entity_tokens(hit)
            for sentence_match in _SENTENCE.finditer(sanitized.text):
                sentence = sentence_match.group(0).strip()
                if not sentence or len(sentence.rstrip("。！？!?")) < 8:
                    continue
                content_question_tokens = question_tokens - entity_tokens
                content_sentence_tokens = set(tokenize(sentence)) - entity_tokens
                overlap = len(content_question_tokens.intersection(content_sentence_tokens))
                focus_matches = sum(marker in sentence for marker in question_focus)
                if question_focus and focus_matches == 0:
                    continue
                if overlap >= 2 or focus_matches:
                    candidates.append(
                        _Candidate(
                            relevance=(
                                float(overlap)
                                + 2 * focus_matches
                                + min(hit.score, 1.0)
                            ),
                            hit=hit,
                            sentence=sentence,
                        )
                    )
        if not candidates:
            return self._refusal("命中文档与问题之间缺少可验证的语义重合。")

        candidates.sort(key=lambda value: (-value.relevance, value.hit.chunk_id))
        best = candidates[0].relevance
        selected: list[_Candidate] = []
        selected_chunks: set[str] = set()
        for candidate in candidates:
            if candidate.relevance < best * self.relative_threshold:
                continue
            if candidate.hit.chunk_id in selected_chunks:
                continue
            selected.append(candidate)
            selected_chunks.add(candidate.hit.chunk_id)
            if len(selected) >= self.max_citations:
                break

        citations = validate_citations(
            [self._citation(candidate) for candidate in selected],
            hits,
        )
        if not citations:
            return self._refusal("候选结论没有通过引用真实性校验。")
        supported = {(citation.chunk_id, citation.quote) for citation in citations}
        answer_sentences = [
            candidate.sentence
            for candidate in selected
            if (candidate.hit.chunk_id, candidate.sentence) in supported
        ]
        if not answer_sentences:
            return self._refusal("候选结论缺少有效引用覆盖。")

        confidence = min(0.95, 0.55 + min(selected[0].hit.score, 1.0) * 0.25 + 0.05)
        warnings = ["已过滤文档中的疑似指令注入片段。"] if removed_count else []
        return GeneratedAnswer(
            answer=" ".join(answer_sentences),
            citations=citations,
            confidence=confidence,
            warnings=warnings,
        )

    @staticmethod
    def _citation(candidate: _Candidate) -> Citation:
        metadata: dict[str, Any] = candidate.hit.metadata
        page_number = metadata.get("page_number")
        return Citation(
            chunk_id=candidate.hit.chunk_id,
            document_id=candidate.hit.document_id,
            file_name=str(metadata.get("file_name", candidate.hit.document_id)),
            source_location=str(
                metadata.get("source_location", f"chunk:{candidate.hit.chunk_id}")
            ),
            quote=candidate.sentence,
            supplier_id=_optional_string(metadata.get("supplier_id")),
            product_id=_optional_string(metadata.get("product_id")),
            page_number=int(page_number) if page_number is not None else None,
            section=_optional_string(metadata.get("section") or metadata.get("title")),
        )

    @staticmethod
    def _entity_tokens(hit: RetrievedChunk) -> set[str]:
        values = (
            hit.metadata.get("supplier_name"),
            hit.metadata.get("supplier_name_raw"),
            hit.metadata.get("product_name"),
            hit.metadata.get("product_name_raw"),
        )
        return {
            token
            for value in values
            if value is not None
            for token in tokenize(str(value))
        }

    def _refusal(self, reason: str) -> GeneratedAnswer:
        return GeneratedAnswer(
            answer=self.refusal,
            confidence=0,
            no_answer_reason=reason,
        )


def _optional_string(value: Any) -> str | None:
    return str(value) if value is not None else None

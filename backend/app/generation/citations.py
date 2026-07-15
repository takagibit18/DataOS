from __future__ import annotations

from collections.abc import Sequence

from app.domain.contracts import Citation, RetrievedChunk


def validate_citations(
    citations: Sequence[Citation],
    hits: Sequence[RetrievedChunk],
) -> list[Citation]:
    """Keep only citations whose source and quoted text match retrieved evidence."""

    evidence = {hit.chunk_id: hit for hit in hits}
    valid: list[Citation] = []
    seen: set[tuple[str, str]] = set()
    for citation in citations:
        hit = evidence.get(citation.chunk_id)
        if hit is None or citation.document_id != hit.document_id:
            continue
        quote = citation.quote.strip()
        if not quote or quote not in hit.text:
            continue
        expected_file = str(hit.metadata.get("file_name", hit.document_id))
        expected_location = str(hit.metadata.get("source_location", f"chunk:{hit.chunk_id}"))
        if citation.file_name != expected_file or citation.source_location != expected_location:
            continue
        key = (citation.chunk_id, quote)
        if key in seen:
            continue
        seen.add(key)
        valid.append(citation)
    return valid

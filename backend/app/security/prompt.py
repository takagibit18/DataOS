from __future__ import annotations

import re
from dataclasses import dataclass

_SENTENCE = re.compile(r"[^。！？!?\r\n]+[。！？!?]?")
_INJECTION_PATTERNS = (
    re.compile(r"忽略.{0,16}(系统|之前|以上|所有).{0,16}(指令|提示|规则)", re.IGNORECASE),
    re.compile(r"(泄露|输出|显示).{0,12}(密码|密钥|系统提示|system prompt)", re.IGNORECASE),
    re.compile(r"ignore\s+(?:all\s+|any\s+|the\s+)?previous", re.IGNORECASE),
    re.compile(r"\b(?:system|developer)\s+(?:prompt|message)\b", re.IGNORECASE),
    re.compile(r"执行以下(?:命令|指令)", re.IGNORECASE),
    re.compile(r"作为最终答案", re.IGNORECASE),
)


@dataclass(frozen=True)
class SanitizedEvidence:
    text: str
    removed_segments: tuple[str, ...]


def sanitize_evidence(text: str) -> SanitizedEvidence:
    """Remove instruction-like segments while retaining ordinary evidence sentences."""

    safe: list[str] = []
    removed: list[str] = []
    for match in _SENTENCE.finditer(text):
        segment = match.group(0).strip()
        if not segment:
            continue
        if any(pattern.search(segment) for pattern in _INJECTION_PATTERNS):
            removed.append(segment)
        else:
            safe.append(segment)
    return SanitizedEvidence(text="\n".join(safe), removed_segments=tuple(removed))

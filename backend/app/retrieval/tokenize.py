from __future__ import annotations

import re
import unicodedata

_SEGMENTS = re.compile(r"[\u4e00-\u9fff]+|[a-z0-9]+(?:[._-][a-z0-9]+)*", re.IGNORECASE)


def tokenize(text: str) -> list[str]:
    """Tokenize Chinese as character bigrams and Latin/number spans as words."""

    normalized = unicodedata.normalize("NFKC", text).casefold()
    tokens: list[str] = []
    for segment in _SEGMENTS.findall(normalized):
        if re.fullmatch(r"[\u4e00-\u9fff]+", segment):
            if len(segment) == 1:
                tokens.append(segment)
            else:
                tokens.extend(segment[index : index + 2] for index in range(len(segment) - 1))
        else:
            tokens.append(segment)
    return tokens

"""Text rules for the Wizard Boxer v0.3.1 neural reference."""

import re
import unicodedata
from collections.abc import Sequence
from math import isfinite


def clean(raw: str) -> str:
    """Apply the published PDF, URL and punctuation normalization before windowing."""
    text = unicodedata.normalize("NFKC", raw).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?<=[a-zA-Z])-\s*\n\s*(?=[a-z])", "", text)
    text = re.sub(r"""(?<=[a-zA-Z)"'][.?!,;])\d{1,3}(?=\s|$)""", "", text)
    text = re.sub(r"\[([^\]]+)\]\(_URL_\d+_\)", r"\1", text)
    text = re.sub(r"_URL_\d+_", "", text)
    text = re.sub(r"(?<=[a-z]\.)(?=[A-Z][a-z])", " ", text)
    text = text.replace("\x60\x60", '"').replace("''", '"')
    text = text.translate(str.maketrans("‘’“”", "''\"\""))
    return " ".join(text.split())


def windows(raw: str) -> list[str]:
    words = clean(raw).split()
    if not words:
        raise ValueError("Empty document")
    spans = []
    if len(words) <= 380:
        spans.append(words)
    else:
        for start in range(0, len(words) - 79, 250):
            spans.append(words[start : start + 300])
            if start + 300 >= len(words):
                break
    return [re.sub(r"\d+(?:[.,]\d+)*", "0", clean(" ".join(span))) for span in spans]


def k2(scores: Sequence[float]) -> float:
    """Require two high-scoring windows when at least two windows exist."""
    if not scores or any(not isfinite(p) or not 0 <= p <= 1 for p in scores):
        raise ValueError("Expected one or more probabilities")
    return scores[0] if len(scores) == 1 else sorted(scores)[-2]

"""Half-open span boundaries count Unicode code points in the original text."""

from collections.abc import Sequence
from dataclasses import dataclass

AUTHORSHIPS = ("human", "ai_generated", "ai_assisted", "unknown")
SPLITS = ("train", "development", "calibration", "test")


@dataclass(frozen=True, slots=True)
class Span:
    start: int
    end: int
    authorship: str


def validate_spans(text: str, spans: Sequence[Span]) -> None:
    """Require ordered, gap-free annotations, including uncertain regions."""
    if not text.strip():
        raise ValueError("Expected nonempty text")

    cursor = 0
    for i, span in enumerate(spans):
        if type(span.start) is not int or type(span.end) is not int:
            raise ValueError(f"Span {i} requires integer code point offsets")
        if span.start != cursor or not cursor < span.end <= len(text):
            raise ValueError(f"Span {i} must start at {cursor} and end in ({cursor}, {len(text)}]")
        if span.authorship not in AUTHORSHIPS:
            raise ValueError(f"Span {i} has invalid authorship {span.authorship!r}")
        cursor = span.end
    if cursor != len(text):
        raise ValueError(f"Annotations stop at {cursor} of {len(text)} code points")


def offset_tables(text: str) -> tuple[list[int], list[int]]:
    """Map every code point boundary, including the end, to UTF-8 bytes and UTF-16 units."""
    utf8 = [0]
    utf16 = [0]
    for char in text:
        utf8.append(utf8[-1] + len(char.encode("utf-8")))
        utf16.append(utf16[-1] + (2 if ord(char) > 0xFFFF else 1))
    return utf8, utf16

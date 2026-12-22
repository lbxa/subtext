import json
from pathlib import Path

import pytest
from subtext_contracts.annotations import Span, offset_tables, validate_spans

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures" / "offsets.json"


@pytest.mark.parametrize(
    "case", json.loads(FIXTURE.read_text(encoding="utf-8")), ids=lambda case: case["id"]
)
def test_offset_tables(case):
    assert offset_tables(case["text"]) == (case["utf8"], case["utf16"])


def test_mixed_text_includes_unknown_and_assisted_spans():
    validate_spans(
        "😀e\u0301?Hi",
        [
            Span(0, 1, "human"),
            Span(1, 3, "ai_generated"),
            Span(3, 4, "unknown"),
            Span(4, 6, "ai_assisted"),
        ],
    )


@pytest.mark.parametrize(
    "spans",
    [
        [],
        [Span(1, 3, "human")],
        [Span(0, 2, "human")],
        [Span(0, 4, "human")],
        [Span(0, 1, "human"), Span(2, 3, "ai_generated")],
        [Span(0, 2, "human"), Span(1, 3, "human")],
        [Span(0, 0, "unknown"), Span(0, 3, "human")],
        [Span(0, 3, "invalid")],
        [Span(False, 3, "human")],
        [Span(0, 3.0, "human")],
    ],
)
def test_invalid_spans(spans):
    with pytest.raises(ValueError):
        validate_spans("A😀B", spans)


def test_empty_records_are_invalid():
    with pytest.raises(ValueError, match="nonempty"):
        validate_spans(" ", [Span(0, 1, "unknown")])

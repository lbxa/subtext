"""Report binary document transfer separately from mixed documents and release checks."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite
from typing import Literal

from subtext_eval.detection import ScoredDocument, evaluate


@dataclass(frozen=True, slots=True)
class Prediction:
    document_id: str
    label: Literal["human", "ai", "mixed"]
    domain: str
    topic_id: str
    word_count: int
    score: float

    def __post_init__(self) -> None:
        if self.label not in ("human", "ai", "mixed"):
            raise ValueError("Invalid reference label")
        for value in (self.document_id, self.domain, self.topic_id):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Missing identity or domain")
        if type(self.word_count) is not int or self.word_count < 1:
            raise ValueError("Expected a positive word count")
        if type(self.score) not in (int, float) or not isfinite(self.score):
            raise ValueError("Invalid prediction score")


def _breakdown(rows: list[ScoredDocument], threshold: float) -> dict[str, int | float | None]:
    humans = sum(not row.is_ai for row in rows)
    ai = len(rows) - humans
    false_flags = sum(not row.is_ai and row.score >= threshold for row in rows)
    misses = sum(row.is_ai and row.score < threshold for row in rows)
    return {
        "human": humans,
        "ai": ai,
        "false_positive": false_flags,
        "false_negative": misses,
        "fpr": false_flags / humans if humans else None,
        "fnr": misses / ai if ai else None,
    }


def transfer_report(
    predictions: Iterable[Prediction], *, expected_ids: frozenset[str], threshold: float
) -> dict[str, object]:
    """Require a complete join, including mixed rows that do not enter binary metrics."""
    pending = set(expected_ids)
    topics: set[str] = set()
    domains: dict[str, list[ScoredDocument]] = defaultdict(list)
    lengths: dict[str, list[ScoredDocument]] = defaultdict(list)
    binary: list[ScoredDocument] = []
    mixed = mixed_flagged = 0
    for row in predictions:
        if row.document_id not in pending:
            raise ValueError("Duplicate or unexpected prediction")
        pending.remove(row.document_id)
        topics.add(row.topic_id)
        if row.label == "mixed":
            mixed += 1
            mixed_flagged += row.score >= threshold
            continue
        item = ScoredDocument(row.document_id, row.label == "ai", row.score)
        binary.append(item)
        domains[row.domain].append(item)
        bucket = "<50" if row.word_count < 50 else "50–149" if row.word_count < 150 else "150+"
        lengths[bucket].append(item)
    if pending:
        raise ValueError(f"{len(pending)} missing predictions")
    metrics = evaluate(binary, threshold=threshold)
    precision = metrics["precision"]
    return {
        "unit": "whole document",
        "threshold": threshold,
        "documents": len(expected_ids),
        "topics": len(topics),
        "binary": metrics,
        "false_discovery_rate": None if precision is None else 1 - precision,
        "mixed": {"documents": mixed, "flagged": mixed_flagged},
        "by_domain": {name: _breakdown(rows, threshold) for name, rows in sorted(domains.items())},
        "by_words": {name: _breakdown(rows, threshold) for name, rows in sorted(lengths.items())},
    }

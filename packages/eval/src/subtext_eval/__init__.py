"""Evaluation of aligned token predictions for Subtext."""

import hashlib
import json

_BINARY = ("human", "ai_generated")
_EXCLUDED = ("unknown", "ai_assisted")
_OUTCOME = {
    ("ai_generated", "ai_generated"): "true_positive",
    ("human", "ai_generated"): "false_positive",
    ("human", "human"): "true_negative",
    ("ai_generated", "human"): "false_negative",
}


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON field")
    return fields


def _index(rows: object, side: str, allowed: tuple[str, ...]) -> dict[str, list[str]]:
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{side} must be a nonempty list")
    indexed = {}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {"document_id", "labels"}:
            raise ValueError(f"{side} rows must contain exactly document_id and labels")
        doc, labels = row["document_id"], row["labels"]
        if not isinstance(doc, str) or not doc.strip():
            raise ValueError(f"invalid document_id in {side}")
        if doc in indexed:
            raise ValueError(f"duplicate document_id in {side}: {doc!r}")
        if not isinstance(labels, list) or not labels or any(x not in allowed for x in labels):
            raise ValueError(f"invalid labels in {side} for {doc!r}")
        indexed[doc] = labels
    return indexed


def score_fixture(raw: bytes) -> dict[str, object]:
    """Check synthetic binary predictions and compare every count to its reviewed value."""
    fixture = json.loads(raw, object_pairs_hook=_unique_fields)
    if not isinstance(fixture, dict) or fixture.keys() != {"truth", "predictions", "expected"}:
        raise ValueError("fixture must contain exactly truth, predictions and expected")
    truth = _index(fixture["truth"], "truth", _BINARY + _EXCLUDED)
    predictions = _index(fixture["predictions"], "predictions", _BINARY)
    if truth.keys() != predictions.keys():
        missing = sorted(truth.keys() - predictions.keys())
        extra = sorted(predictions.keys() - truth.keys())
        raise ValueError(f"prediction IDs differ: missing={missing}, extra={extra}")

    counts = dict.fromkeys(
        (*_OUTCOME.values(), *_EXCLUDED, "human_documents", "flagged_human_documents"), 0
    )
    for doc, labels in truth.items():
        guesses = predictions[doc]
        if len(guesses) != len(labels):
            raise ValueError(f"token count mismatch for {doc!r}")
        if all(label == "human" for label in labels):
            counts["human_documents"] += 1
            counts["flagged_human_documents"] += int("ai_generated" in guesses)
        for label, guess in zip(labels, guesses, strict=True):
            outcome = label if label in _EXCLUDED else _OUTCOME[label, guess]
            counts[outcome] += 1

    expected = fixture["expected"]
    if not isinstance(expected, dict) or any(type(n) is not int for n in expected.values()):
        raise ValueError("expected must be an object of integer counts")
    if counts != expected:
        raise ValueError(f"count mismatch: expected {expected}, got {counts}")

    tp = counts["true_positive"]
    if not counts["human_documents"] or not (tp + counts["false_negative"]):
        raise ValueError("synthetic checks need human documents and generated tokens")
    return {
        "suite": "synthetic",
        "fixture_sha256": hashlib.sha256(raw).hexdigest(),
        "counts": counts,
        "token_f1": 2 * tp / (2 * tp + counts["false_positive"] + counts["false_negative"]),
        "human_document_fpr": counts["flagged_human_documents"] / counts["human_documents"],
    }

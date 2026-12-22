"""Binary document scores at a threshold fixed on a separate calibration split."""

from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from dataclasses import dataclass
from math import inf, isfinite, nextafter, sqrt
from numbers import Real
from statistics import NormalDist
from sys import float_info
from typing import TypedDict

_Z = NormalDist().inv_cdf(0.975)


def _finite(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{field} must be a real number")
    try:
        number = float(value)
    except OverflowError as error:
        raise ValueError(f"{field} exceeds float range") from error
    if not isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


@dataclass(frozen=True, slots=True)
class ScoredDocument:
    """Higher scores indicate stronger evidence of AI generation."""

    document_id: str
    is_ai: bool
    score: float

    def __post_init__(self) -> None:
        if not isinstance(self.document_id, str):
            raise TypeError("document_id must be a string")
        if not self.document_id.strip():
            raise ValueError("document_id must be a nonempty string")
        if not isinstance(self.is_ai, bool):
            raise TypeError("is_ai must be a boolean")
        object.__setattr__(self, "score", _finite(self.score, "score"))


class DetectionMetrics(TypedDict):
    true_positive: int
    true_negative: int
    false_positive: int
    false_negative: int
    fpr: float
    fnr: float
    recall: float
    precision: float | None
    f1: float
    auroc: float
    fpr_ci95: list[float]
    recall_ci95: list[float]


def _scores(rows: Iterable[ScoredDocument]) -> tuple[tuple[float, ...], tuple[float, ...]]:
    seen: set[str] = set()
    human: list[float] = []
    ai: list[float] = []
    for row in rows:
        if not isinstance(row, ScoredDocument):
            raise TypeError("Expected a ScoredDocument")
        if row.document_id in seen:
            raise ValueError(f"Duplicate document_id {row.document_id!r}")
        seen.add(row.document_id)
        (ai if row.is_ai else human).append(row.score)
    if not human:
        raise ValueError("At least one human document is required")
    human.sort()
    return tuple(human), tuple(ai)


def calibrate(rows: Iterable[ScoredDocument], *, target_fpr: float) -> float:
    """Choose the lowest finite threshold with empirical human FPR at most target_fpr.

    Pass calibration rows only. Lowering the threshold can only increase recall,
    so human scores alone suffice. All scores equal to the threshold count as AI.
    """
    cap = _finite(target_fpr, "target_fpr")
    if not 0 <= cap <= 1:
        raise ValueError("target_fpr must be in [0, 1]")
    human, _ = _scores(rows)
    for rank, score in enumerate(reversed(human), 1):
        if rank / len(human) > cap:
            # Exclude this entire tie group, keeping even the next representable score.
            threshold = nextafter(score, inf)
            if not isfinite(threshold):
                raise ValueError("No finite threshold can satisfy target_fpr")
            return threshold
    return -float_info.max


def _wilson(count: int, total: int) -> list[float]:
    """Two-sided 95% Wilson interval without continuity correction."""
    p = count / total
    adjustment = _Z**2 / total
    center = p + adjustment / 2
    margin = _Z * sqrt((p * (1 - p) + adjustment / 4) / total)
    return [
        0.0 if count == 0 else (center - margin) / (1 + adjustment),
        1.0 if count == total else (center + margin) / (1 + adjustment),
    ]


def evaluate(rows: Iterable[ScoredDocument], *, threshold: float) -> DetectionMetrics:
    """Score each document once using score >= threshold and a half win for AUROC ties."""
    cut = _finite(threshold, "threshold")
    human, ai = _scores(rows)
    if not ai:
        raise ValueError("At least one AI document is required")
    tn = bisect_left(human, cut)
    fp = len(human) - tn
    fn = sum(score < cut for score in ai)
    tp = len(ai) - fn
    # Each lower human score contributes twice and each equal score once.
    twice_wins = sum(bisect_left(human, s) + bisect_right(human, s) for s in ai)
    return {
        "true_positive": tp,
        "true_negative": tn,
        "false_positive": fp,
        "false_negative": fn,
        "fpr": fp / len(human),
        "fnr": fn / len(ai),
        "recall": tp / len(ai),
        "precision": tp / (tp + fp) if tp + fp else None,
        "f1": 2 * tp / (2 * tp + fp + fn),
        "auroc": twice_wins / (2 * len(human) * len(ai)),
        "fpr_ci95": _wilson(fp, len(human)),
        "recall_ci95": _wilson(tp, len(ai)),
    }

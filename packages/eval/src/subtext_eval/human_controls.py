"""Score final, visible marks on the frozen human-only control manifest."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import sqrt
from statistics import NormalDist

CONTROLS_PER_ROUND = 250_000
_Z = NormalDist().inv_cdf(0.95)


def upper_95(errors: int, n: int) -> float:
    """One-sided Wilson upper bound without continuity correction."""
    if type(n) is not int or type(errors) is not int or not 0 <= errors <= n or n == 0:
        raise ValueError("Expected a positive sample size with valid error count")
    p = errors / n
    adjustment = _Z**2 / n
    margin = _Z * sqrt((p * (1 - p) + adjustment / 4) / n)
    return (p + adjustment / 2 + margin) / (1 + adjustment)


@dataclass(frozen=True, slots=True)
class HumanControlReport:
    documents: int
    fine: int
    medium: int
    coarse: int
    flagged: int

    def __post_init__(self) -> None:
        modes = (self.fine, self.medium, self.coarse)
        counts = (self.documents, self.flagged, *modes)
        if any(type(n) is not int or n < 0 for n in counts) or self.documents == 0:
            raise ValueError("Expected nonnegative counts and at least one human document")
        if not max(modes) <= self.flagged <= min(self.documents, sum(modes)):
            raise ValueError("Inconsistent union of highlighted documents")

    @property
    def rate(self) -> float:
        return self.flagged / self.documents

    @property
    def upper_95(self) -> float:
        return upper_95(self.flagged, self.documents)

    @property
    def passes_human_limit(self) -> bool:
        return self.documents == CONTROLS_PER_ROUND and self.upper_95 <= 0.01


def score_human_controls(manifest: Iterable[object], scans: Iterable[object]) -> HumanControlReport:
    """Join two projections of the reviewed manifest and completed browser scans.

    Use small cohorts for fixture checks only. The caller verifies the provenance
    and independence of source groups before freezing the manifest.
    """
    pending: set[str] = set()
    groups: set[str] = set()
    for row in manifest:
        match row:
            case {"document_id": str() as doc, "source_group_id": str() as group}:
                if not doc.strip() or not group.strip():
                    raise ValueError("Empty control identity")
                if doc in pending or group in groups:
                    raise ValueError("Duplicate control document or source group")
                pending.add(doc)
                groups.add(group)
            case _:
                raise ValueError("Invalid control manifest entry")

    fine = medium = coarse = flagged = 0
    for scan in scans:
        match scan:
            case {
                "document_id": str() as doc,
                "complete": True,
                "fine": bool() as token_mark,
                "medium": bool() as sentence_mark,
                "coarse": bool() as paragraph_mark,
            }:
                if doc not in pending:
                    raise ValueError("Unexpected or repeated control scan")
                pending.remove(doc)
                fine += token_mark
                medium += sentence_mark
                coarse += paragraph_mark
                flagged += token_mark or sentence_mark or paragraph_mark
            case _:
                raise ValueError("Incomplete or invalid control scan")
    if pending:
        raise ValueError(f"Missing scans for {len(pending)} human controls")
    return HumanControlReport(len(groups), fine, medium, coarse, flagged)

import pytest
from subtext_eval.transfer import Prediction, transfer_report

_ROWS = (
    Prediction("a", "human", "review", "1", 49, 0.1),
    Prediction("b", "ai", "review", "1", 50, 0.4),
    Prediction("c", "human", "essay", "2", 150, 0.5),
    Prediction("d", "mixed", "essay", "2", 150, 0.9),
)
_IDS = frozenset("abcd")


def test_mixed_does_not_inflate_binary_metrics() -> None:
    report = transfer_report(_ROWS, expected_ids=_IDS, threshold=0.5)
    assert report == transfer_report(reversed(_ROWS), expected_ids=_IDS, threshold=0.5)
    assert report["mixed"] == {"documents": 1, "flagged": 1}
    assert report["false_discovery_rate"] == 1.0
    assert report["topics"] == 2
    domains = report["by_domain"]
    assert isinstance(domains, dict)
    assert domains["essay"]["fnr"] is None
    assert domains["review"]["fnr"] == 1.0


def test_incomplete_or_duplicate_mixed_records_invalidate_the_run() -> None:
    with pytest.raises(ValueError, match="missing"):
        transfer_report(_ROWS[:-1], expected_ids=_IDS, threshold=0.5)
    with pytest.raises(ValueError, match="Duplicate"):
        transfer_report((*_ROWS, _ROWS[-1]), expected_ids=_IDS, threshold=0.5)

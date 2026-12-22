import json
from dataclasses import FrozenInstanceError, replace
from math import inf, nan, nextafter
from sys import float_info

import pytest
from subtext_eval.detection import ScoredDocument, calibrate, evaluate

HUMAN = ScoredDocument("human", False, -2.0)
AI = ScoredDocument("ai", True, 0.0)


def test_inclusive_threshold_tied_ranks_and_wilson_intervals() -> None:
    rows = [
        HUMAN,
        ScoredDocument("h1", False, -1.0),
        ScoredDocument("h2", False, 0.0),
        ScoredDocument("h3", False, 1.0),
        ScoredDocument("a1", True, -2.0),
        AI,
        ScoredDocument("a2", True, 1.0),
    ]
    report = evaluate(iter(rows), threshold=0.0)
    assert report == evaluate(reversed(rows), threshold=0.0)
    assert report == {
        "true_positive": 2,
        "true_negative": 2,
        "false_positive": 2,
        "false_negative": 1,
        "fpr": 1 / 2,
        "fnr": 1 / 3,
        "recall": 2 / 3,
        "precision": 1 / 2,
        "f1": 4 / 7,
        "auroc": 13 / 24,
        "fpr_ci95": pytest.approx([0.15003898915, 0.84996101085]),
        "recall_ci95": pytest.approx([0.20765960080, 0.93850805528]),
    }


def test_no_predictions_and_all_tied_scores() -> None:
    rows = [replace(HUMAN, score=0.0), AI]
    report = evaluate(rows, threshold=1.0)
    assert json.loads(json.dumps(report, allow_nan=False))["precision"] is None
    assert report["auroc"] == 0.5
    assert report["f1"] == report["fpr_ci95"][0] == 0.0
    assert evaluate(rows, threshold=0.0)["recall_ci95"][1] == 1.0


def test_calibration_excludes_whole_tie_group_without_losing_adjacent_score() -> None:
    adjacent = nextafter(-2.0, inf)
    rows = [HUMAN, replace(HUMAN, document_id="tie"), ScoredDocument("higher", False, -1.0)]
    threshold = calibrate(iter(rows), target_fpr=2 / 3)
    assert threshold == adjacent
    mixed = [*rows, AI, ScoredDocument("near", True, adjacent), ScoredDocument("equal", True, -2.0)]
    assert calibrate(reversed(mixed), target_fpr=2 / 3) == threshold
    assert evaluate(mixed, threshold=threshold)["fpr"] == 1 / 3
    assert evaluate(mixed, threshold=threshold)["recall"] == 2 / 3
    assert evaluate(mixed, threshold=-2.0)["fpr"] == 1.0


def test_cap_with_a_nonexact_float_product() -> None:
    rows = [ScoredDocument(str(i), False, float(i)) for i in range(100)]
    threshold = calibrate(rows, target_fpr=0.29)
    assert sum(row.score >= threshold for row in rows) == 29


def test_extreme_caps_and_frozen_threshold_on_new_data() -> None:
    threshold = calibrate([HUMAN], target_fpr=0)
    assert threshold > HUMAN.score
    held_out = [ScoredDocument("new", False, 1.0), AI]
    assert evaluate(held_out, threshold=threshold)["fpr"] == 1.0
    assert calibrate([HUMAN], target_fpr=1) <= HUMAN.score
    with pytest.raises(ValueError, match="No finite threshold"):
        calibrate([replace(HUMAN, score=float_info.max)], target_fpr=0)


@pytest.mark.parametrize("field", ["document_id", "is_ai", "score"])
def test_document_is_immutable(field: str) -> None:
    revised = replace(AI, score=4.0)
    assert revised.score == 4.0 and AI.score == 0.0
    with pytest.raises(FrozenInstanceError):
        setattr(AI, field, None)


@pytest.mark.parametrize(
    ("field", "value"),
    [("document_id", " "), ("is_ai", 1), ("score", "1.5"), ("score", True), ("score", nan)],
)
def test_reject_invalid_document(field: str, value: object) -> None:
    with pytest.raises((ValueError, TypeError), match=field):
        replace(AI, **{field: value})


@pytest.mark.parametrize("bad", [nan, inf, -inf, False])
def test_reject_invalid_thresholds(bad: float) -> None:
    with pytest.raises((ValueError, TypeError), match="threshold"):
        evaluate([HUMAN, AI], threshold=bad)
    with pytest.raises((ValueError, TypeError), match="target_fpr"):
        calibrate([HUMAN], target_fpr=bad)


@pytest.mark.parametrize("bad", [-0.1, 1.01])
def test_cap_is_a_probability(bad: float) -> None:
    with pytest.raises(ValueError, match="target_fpr"):
        calibrate([HUMAN], target_fpr=bad)


@pytest.mark.parametrize(
    ("rows", "reason"),
    [([], "human"), ([AI], "human"), ([HUMAN, HUMAN], "Duplicate"), ([None], "ScoredDocument")],
)
def test_reject_bad_inputs(rows: list[ScoredDocument], reason: str) -> None:
    with pytest.raises((ValueError, TypeError), match=reason):
        calibrate(rows, target_fpr=0.01)
    with pytest.raises((ValueError, TypeError), match=reason):
        evaluate(rows, threshold=0.0)


def test_combined_metrics_require_positive_examples() -> None:
    with pytest.raises(ValueError, match="AI document"):
        evaluate([HUMAN], threshold=-1.0)

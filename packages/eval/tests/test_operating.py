import json
from dataclasses import asdict

import pytest
from subtext_eval.operating import Detector, by_length, freeze, parse_detector


def test_only_controls_set_cutoff_and_shifted_score_scales_are_equivalent() -> None:
    controls = {str(i): {"x": float(i), "y": 40.0 * i - 20} for i in range(1000)}
    model = freeze(controls, ("x", "y"), target_fpr=0.005)
    raw = json.loads(json.dumps(asdict(model)))
    restored = parse_detector(raw)
    controls["test"] = {"x": 0.0, "y": -20.0}
    assert restored == model
    assert sum(model.score(row) >= model.threshold for row in controls.values()) == 5
    assert model.score(controls["10"]) < model.score(controls["20"])
    with pytest.raises(KeyError):
        restored.score({"x": 1.0})
    with pytest.raises(ValueError):
        restored.score({"x": float("nan"), "y": 0.0})


def test_ties_at_cutoff_cannot_exceed_the_cap() -> None:
    controls = {str(i): {"x": 1.0} for i in range(1000)}
    model = freeze(controls, ("x",), target_fpr=0.005)
    assert model.threshold > 1.0
    assert model.score({"x": model.threshold}) == model.threshold


def test_length_control_freezes_distinct_tails_and_scores_every_document() -> None:
    lengths = {"a": 49, "b": 50, "c": 149, "d": 150}
    rows = {k: {"x": float(n)} for k, n in lengths.items()}
    base = freeze(rows, ("x",), target_fpr=0.0)
    detector = by_length(base, rows, lengths, target_fpr=0.0)
    restored = parse_detector(json.loads(json.dumps(asdict(detector))))
    assert restored == detector
    assert all(restored.score(rows[k], n) < 0 for k, n in lengths.items())
    assert restored.score({"x": 110.0}, 49) > 0
    assert restored.score({"x": 110.0}, 50) < 0
    assert restored.score({"x": 150.0}, 149) > 0
    assert restored.score({"x": 150.0}, 150) < 0
    with pytest.raises(ValueError, match="Word count"):
        detector.score({"x": 0.0})
    with pytest.raises(ValueError):
        by_length(base, rows, dict.fromkeys(lengths, 50), target_fpr=0.01)


def test_invalid_frozen_detector_is_rejected() -> None:
    for raw in (
        None,
        {},
        {"components": [], "threshold": 1.0},
        {"components": [{}], "threshold": 1.0},
    ):
        with pytest.raises(ValueError):
            parse_detector(raw)
    with pytest.raises(ValueError):
        Detector((), 0.0)
    with pytest.raises(ValueError):
        freeze({}, ("x",), target_fpr=0.01)
    with pytest.raises(ValueError):
        freeze({"1": {"x": 0.0}, "2": {"x": 2.0}}, ("x", "x"), target_fpr=0.01)

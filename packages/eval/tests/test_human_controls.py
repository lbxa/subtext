import pytest
from subtext_eval.human_controls import HumanControlReport, score_human_controls, upper_95


@pytest.mark.parametrize(("errors", "n"), [(0, 0), (-1, 5), (6, 5), (True, 5), (1, 2.5)])
def test_bound_rejects_invalid_samples(errors: int, n: int) -> None:
    with pytest.raises(ValueError):
        upper_95(errors, n)


@pytest.mark.parametrize(
    ("flagged", "upper", "passes"),
    [
        (2418, 0.009999310569432686, True),
        (2419, 0.010003376435038212, False),
        (2500, 0.01033266572731117, False),
    ],
)
def test_approved_limit(flagged: int, upper: float, passes: bool) -> None:
    report = HumanControlReport(250_000, flagged, 0, 0, flagged)
    assert report.upper_95 == pytest.approx(upper, abs=1e-14)
    assert report.passes_human_limit is passes


def test_wrong_sample_size_cannot_pass_even_with_zero_flags() -> None:
    report = HumanControlReport(249_999, 0, 0, 0, 0)
    assert report.upper_95 < 0.01
    assert not report.passes_human_limit


def test_count_union_by_document_id_once_across_modes() -> None:
    manifest = [{"document_id": doc, "source_group_id": doc} for doc in "abcd"]
    scans = [
        {"document_id": "a", "complete": True, "fine": True, "medium": True, "coarse": True},
        {"document_id": "b", "complete": True, "fine": False, "medium": True, "coarse": False},
        {"document_id": "c", "complete": True, "fine": False, "medium": False, "coarse": True},
        {"document_id": "d", "complete": True, "fine": False, "medium": False, "coarse": False},
    ]
    report = score_human_controls(manifest, reversed(scans))
    assert report == HumanControlReport(4, 1, 2, 2, 3)
    assert report.rate == 0.75
    scans.clear()
    assert report.flagged == 3


def test_bad_control_groups_cannot_be_counted_as_independent() -> None:
    with pytest.raises(ValueError, match="Duplicate"):
        score_human_controls([{"document_id": doc, "source_group_id": "same"} for doc in "ab"], [])


@pytest.mark.parametrize("invalid", [False, 0, 1, None, "complete"])
def test_require_completed_scans(invalid: object) -> None:
    scan = {"document_id": "a", "complete": invalid, "fine": False, "medium": True, "coarse": True}
    with pytest.raises(ValueError, match="Incomplete"):
        score_human_controls([{"document_id": "a", "source_group_id": "A"}], [scan])


def test_missing_invalid_and_repeated_scans_cannot_change_the_denominator() -> None:
    manifest = [{"document_id": "a", "source_group_id": "A"}]
    scan = {"document_id": "a", "complete": True, "fine": True, "medium": False, "coarse": False}
    with pytest.raises(ValueError, match="Missing"):
        score_human_controls(manifest, [])
    with pytest.raises(ValueError, match="Incomplete"):
        score_human_controls(manifest, [{"complete": True, "document_id": "a"}])
    with pytest.raises(ValueError, match="invalid"):
        score_human_controls(manifest, [{**scan, "fine": 0}])
    with pytest.raises(ValueError, match="Unexpected"):
        score_human_controls(manifest, [{**scan, "document_id": "b"}])
    with pytest.raises(ValueError, match="repeated"):
        score_human_controls(manifest, [scan, scan])

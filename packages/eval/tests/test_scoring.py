import hashlib
import json
from pathlib import Path

import pytest
from subtext_eval import score_fixture

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures" / "scoring.json"


@pytest.fixture
def case():
    return json.loads(FIXTURE.read_bytes())


def test_reviewed_synthetic_counts_and_rates(case):
    raw = FIXTURE.read_bytes()
    assert score_fixture(raw) == {
        "suite": "synthetic",
        "fixture_sha256": hashlib.sha256(raw).hexdigest(),
        "counts": case["expected"],
        "token_f1": 4 / 7,
        "human_document_fpr": 1 / 2,
    }


def test_order_does_not_change_scores(case):
    baseline = score_fixture(FIXTURE.read_bytes())
    case["truth"].reverse()
    case["predictions"].sort(key=lambda row: row["document_id"])
    reordered = score_fixture(json.dumps(case).encode())
    assert reordered.pop("fixture_sha256") != baseline.pop("fixture_sha256")
    assert reordered == baseline


def test_multiple_false_positives_count_as_one_flagged_document(case):
    flagged = next(r for r in case["predictions"] if r["document_id"] == "human-flagged")
    flagged["labels"][0] = "ai_generated"
    case["expected"]["false_positive"] += 1
    case["expected"]["true_negative"] -= 1
    result = score_fixture(json.dumps(case).encode())
    assert result["human_document_fpr"] == 1 / 2
    assert result["token_f1"] == 4 / 8


def test_predictions_on_unknown_or_assisted_tokens_do_not_affect_binary_counts(case):
    masked = next(r for r in case["predictions"] if r["document_id"] == "masked")
    masked["labels"] = ["human", "human"]
    assert score_fixture(json.dumps(case).encode())["counts"] == case["expected"]


def test_reject_changed_prediction_even_with_aligned_ids_and_lengths(case):
    mixed = next(r for r in case["predictions"] if r["document_id"] == "mixed")
    mixed["labels"][0] = "human"
    with pytest.raises(ValueError, match="count mismatch"):
        score_fixture(json.dumps(case).encode())


@pytest.mark.parametrize("side", ["truth", "predictions"])
def test_missing_or_extra_document(case, side):
    case[side].pop()
    with pytest.raises(ValueError, match="prediction IDs differ"):
        score_fixture(json.dumps(case).encode())


@pytest.mark.parametrize("side", ["truth", "predictions"])
def test_duplicate_document(case, side):
    case[side].append(case[side][0])
    with pytest.raises(ValueError, match="duplicate document_id"):
        score_fixture(json.dumps(case).encode())


@pytest.mark.parametrize(
    ("labels", "reason"),
    [
        (["human"], "token count mismatch"),
        ([], "invalid labels in predictions"),
        (["unknown"], "invalid labels in predictions"),
        (["typo"], "invalid labels in predictions"),
    ],
)
def test_bad_prediction(case, labels, reason):
    case["predictions"][0]["labels"] = labels
    with pytest.raises(ValueError, match=reason):
        score_fixture(json.dumps(case).encode())


@pytest.mark.parametrize("n", [True, 1.0, 0, 2])
def test_reject_incorrect_expected_counts(case, n):
    case["expected"]["unknown"] = n
    with pytest.raises(ValueError, match="integer counts|count mismatch"):
        score_fixture(json.dumps(case).encode())


@pytest.mark.parametrize("raw", [b"{", b"null", b'{"truth": [], "truth": []}', b"{}"])
def test_malformed_fixture(raw):
    with pytest.raises(ValueError):
        score_fixture(raw)

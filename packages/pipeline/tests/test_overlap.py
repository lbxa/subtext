import pytest
from subtext_pipeline.overlap import ReservedPassages, words


def test_short_duplicate_survives_formatting_changes() -> None:
    original = ["The café closes at six."]
    reserved = ReservedPassages.from_texts(original)
    original.clear()
    assert reserved.overlaps(words("The CAFE\u0301 closes at six!"))
    assert not reserved.overlaps(words("The café closes at seven."))


def test_shared_passages_at_different_offsets() -> None:
    tokens = tuple(f"w{i}" for i in range(60))
    reserved = ReservedPassages.from_texts([" ".join(tokens)])
    for offset in range(6):
        assert reserved.overlaps(("prefix", *tokens[offset : offset + 17], "suffix"))
    assert not reserved.overlaps(("prefix", *tokens[:11]))


def test_empty_reservation_is_not_an_audit() -> None:
    with pytest.raises(ValueError, match="empty corpus"):
        ReservedPassages.from_texts(["..."])

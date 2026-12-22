import pytest

from scripts.boxer_text import k2, windows


def test_reference_cleanup() -> None:
    assert windows("‘Re-\r\npair’ [link](_URL_3_) _URL_1_ a.Beta.12 “１２,345.1”") == [
        "'Repair' link a. Beta. \"0\""
    ]
    with pytest.raises(ValueError):
        windows(" _URL_1_")


@pytest.mark.parametrize(
    ("size", "lengths"),
    [(380, [380]), (381, [300, 131]), (550, [300, 300]), (579, [300, 300]), (580, [300, 300, 80])],
)
def test_window_overlap_and_minimum_tail(size: int, lengths: list[int]) -> None:
    assert [len(span.split()) for span in windows("sample " * size)] == lengths


def test_second_highest_window() -> None:
    assert k2([0.8]) == 0.8
    assert k2([0.3, 0.9]) == 0.3
    assert k2([0.8, 0.2, 0.9]) == 0.8
    for invalid in ([], [float("nan")], [1.1]):
        with pytest.raises(ValueError):
            k2(invalid)

import pytest
from subtext_training.contrast import HELD_GENERATOR, Record, partition
from subtext_training.fit_lexical import Example


def rec(
    key: int, source: str = "arxiv", generator: str = "", method: str = "", *, cal: bool = False
) -> Record:
    doc = Example(f"{key:x}", "Some text", bool(generator))
    return Record.from_metadata(doc, (source, method, generator), calibration=cal)


def test_reserve_generator_on_both_sides_of_a_rewrite() -> None:
    bot = HELD_GENERATOR
    rows = [
        rec(1),
        rec(2),
        rec(3, generator=bot),
        rec(4, generator=bot + ">B", method="rewrite"),
        rec(5, generator="A>" + bot, method="edit"),
        rec(6, generator="A"),
        rec(7, cal=True),
    ]
    part = partition(rows, split="generator", recipe="original")
    assert part.controls == (rows[6].example,)
    assert part.train == (rows[0], rows[5])
    assert part.evaluation == tuple(rows[1:4])


def test_unseen_sources_absent_from_fit_and_calibration() -> None:
    rows = [
        rec(1, "human:asap2"),
        rec(2, "ai:asap2", "A"),
        rec(3, "human:docs-k8s", cal=True),
        rec(4, "human:europarl", cal=True),
        rec(5, "ai:mirror-oasst2", "A"),
        rec(6, "human:oasst2"),
        rec(7, cal=True),
    ]
    part = partition(rows, split="source", recipe="balanced")
    assert part.controls == (rows[6].example,)
    assert part.train == tuple(rows[4:6])
    assert {row.domain for row in part.train} == {"oasst2"}
    assert part.evaluation == tuple(rows[:2])


def test_mixed_sampling_is_deterministic_and_never_adds_to_evaluation() -> None:
    rows = [rec(i, generator="A>B", method="edit") for i in range(1, 9)]
    assert partition(rows, split="transfer", recipe="balanced").train == ()
    result = partition(reversed(rows), split="transfer", recipe="mixed")
    assert result.train == (rows[7], rows[3])
    assert not result.evaluation


def test_reject_invalid_group_label_or_metadata() -> None:
    with pytest.raises(ValueError, match="Repeated"):
        partition([rec(1), rec(1)], split="generator", recipe="original")
    with pytest.raises(ValueError, match="human"):
        rec(2, generator="generator", cal=True)
    with pytest.raises(ValueError, match="source"):
        rec(3, "human:")
    with pytest.raises(ValueError, match="metadata"):
        Record.from_metadata(Example("ff", "sample", False), None, calibration=False)

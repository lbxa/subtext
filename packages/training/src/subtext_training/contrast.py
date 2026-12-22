"""Separate withheld sources, generators and rewritten examples in lexical research."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from subtext_training.fit_lexical import Example

type Split = Literal["source", "generator", "transfer"]
type Recipe = Literal["original", "direct", "balanced", "mixed"]
HELD_SOURCES = frozenset({"europarl", "asap2", "docs-k8s"})
HELD_GENERATOR = "openai/gpt-oss-20b"


@dataclass(frozen=True, slots=True)
class Record:
    example: Example
    domain: str
    method: str
    generator: str
    calibration: bool

    @classmethod
    def from_metadata(cls, example: Example, metadata: object, *, calibration: bool) -> Record:
        match metadata:
            case (str() as source, str() as method, str() as generator):
                domain = source.split(":")[-1].removeprefix("mirror-")
                if not domain.strip() or (example.is_ai and not generator.strip()):
                    raise ValueError("Missing source or generator")
                if calibration and example.is_ai:
                    raise ValueError("Calibration must contain only human documents")
                return cls(example, domain, method, generator, calibration)
            case _:
                raise ValueError("Missing GPTTrace metadata")


@dataclass(frozen=True, slots=True)
class Partition:
    train: tuple[Record, ...]
    controls: tuple[Example, ...]
    evaluation: tuple[Record, ...]


def partition(records: Iterable[Record], *, split: Split, recipe: Recipe) -> Partition:
    """Partition before fitting vocabulary, weights or thresholds. Drop ambiguous rewrites."""
    if split not in ("source", "generator", "transfer") or recipe not in (
        "original",
        "direct",
        "balanced",
        "mixed",
    ):
        raise ValueError("Unknown experiment")
    train, controls, evaluation = [], [], []
    seen: set[str] = set()
    for row in records:
        doc = row.example
        if doc.group_id in seen:
            raise ValueError("Repeated document group")
        seen.add(doc.group_id)
        if row.calibration:
            if split != "source" or row.domain not in HELD_SOURCES:
                controls.append(doc)
        elif split == "source" and row.domain in HELD_SOURCES:
            if not row.method:
                evaluation.append(row)
        elif split == "generator" and (
            HELD_GENERATOR in row.generator or (not doc.is_ai and int(doc.group_id, 16) % 5 == 2)
        ):
            # Hold out the generator in either position. Report edits only when
            # the underlying generation itself came from the withheld model.
            if not row.method or row.generator.startswith(HELD_GENERATOR + ">"):
                evaluation.append(row)
        elif (
            not row.method
            or recipe == "original"
            or (recipe == "mixed" and int(doc.group_id, 16) % 4 == 0)
        ):
            train.append(row)
    return Partition(tuple(train), tuple(controls), tuple(evaluation))

"""Freeze document cutoffs on human controls, independently of the evaluation labels."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from statistics import median

from subtext_eval.detection import ScoredDocument, calibrate


@dataclass(frozen=True, slots=True)
class Component:
    name: str
    center: float
    scale: float

    def __post_init__(self) -> None:
        if (
            not self.name
            or not isfinite(self.center)
            or not isfinite(self.scale)
            or self.scale <= 0
        ):
            raise ValueError("Invalid score scale")


@dataclass(frozen=True, slots=True)
class Detector:
    components: tuple[Component, ...]
    threshold: float
    by_length: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "components", tuple(self.components))
        object.__setattr__(self, "by_length", tuple(self.by_length))
        if self.by_length and (
            self.threshold != 0
            or len(self.by_length) != 3
            or not all(map(isfinite, self.by_length))
        ):
            raise ValueError("Invalid length cutoffs")
        if not self.components or not isfinite(self.threshold):
            raise ValueError("Invalid cutoff")
        if len({c.name for c in self.components}) != len(self.components):
            raise ValueError("Duplicate component")

    def score(self, row: Mapping[str, float], word_count: int | None = None) -> float:
        values = [(row[c.name] - c.center) / c.scale for c in self.components]
        score = sum(values) / len(values)
        if self.by_length:
            if type(word_count) is not int or word_count <= 0:
                raise ValueError("Word count required for a length-specific decision")
            score -= self.by_length[bucket(word_count)]
        if not isfinite(score):
            raise ValueError("Non-finite score")
        return score


def bucket(words: int) -> int:
    return 0 if words < 50 else 1 if words < 150 else 2


def by_length(
    model: Detector,
    controls: Mapping[str, Mapping[str, float]],
    lengths: Mapping[str, int],
    *,
    target_fpr: float,
) -> Detector:
    if any(type(lengths[k]) is not int or lengths[k] <= 0 for k in controls):
        raise ValueError("Missing or invalid calibration length")
    cutoffs = tuple(
        calibrate(
            (
                ScoredDocument(k, False, model.score(row))
                for k, row in controls.items()
                if bucket(lengths[k]) == i
            ),
            target_fpr=target_fpr,
        )
        for i in range(3)
    )
    return Detector(model.components, 0.0, cutoffs)


def freeze(
    controls: Mapping[str, Mapping[str, float]], names: Sequence[str], *, target_fpr: float
) -> Detector:
    """For blends, express each margin relative to its median and upper human tail."""
    if not controls:
        raise ValueError("No calibration documents")
    components: list[Component] = []
    for name in names:
        if len(names) == 1:
            components.append(Component(name, 0.0, 1.0))
            continue
        scores = [ScoredDocument(key, False, row[name]) for key, row in controls.items()]
        center = median(s.score for s in scores)
        scale = calibrate(scores, target_fpr=target_fpr) - center
        components.append(Component(name, center, scale))
    normalized = Detector(tuple(components), 0.0)
    threshold = calibrate(
        (ScoredDocument(key, False, normalized.score(row)) for key, row in controls.items()),
        target_fpr=target_fpr,
    )
    return Detector(normalized.components, threshold)


def parse_detector(value: object) -> Detector:
    match value:
        case {
            "components": list() as items,
            "threshold": float() as threshold,
            "by_length": list() as cuts,
        } if all(isinstance(x, float) for x in cuts):
            parsed = []
            for item in items:
                match item:
                    case {
                        "name": str() as name,
                        "center": float() as center,
                        "scale": float() as scale,
                    }:
                        parsed.append(Component(name, center, scale))
                    case _:
                        raise ValueError("Invalid detector component")
            return Detector(tuple(parsed), threshold, tuple(cuts))
        case _:
            raise ValueError("Invalid frozen detector")

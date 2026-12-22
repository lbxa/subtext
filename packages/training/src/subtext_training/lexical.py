"""Portable binary text features. Keep parity with the extension's lexical scorer."""

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite, sqrt
from types import MappingProxyType

_TOKENS = re.compile(r"[a-z]+|[0-9]+|[.,!?;:'\"()\[\]/%&\-]|[—–…]")


def features(text: str) -> Iterable[str]:
    # Match ASCII words and selected punctuation in both runtimes. Preserve
    # sentence boundaries and abstract away the specific numbers in a document.
    normalized = text.lower().replace("’", "'").replace("“", '"').replace("”", '"')
    tokens = ["0" if t.isdecimal() else t for t in _TOKENS.findall(normalized)]
    yield from tokens
    for first, second in pairwise(tokens):
        yield first + " " + second
    stream = " ".join(tokens)
    for index in range(len(stream) - 2):
        yield "~" + stream[index : index + 3]


@dataclass(frozen=True, slots=True)
class LexicalModel:
    """Binary TF–IDF linear model with the IDF multiplied into each weight."""

    intercept: float
    weights: Mapping[str, tuple[float, float]]

    def __post_init__(self) -> None:
        if not isfinite(self.intercept) or not self.weights:
            raise ValueError("Missing lexical model weights or non-finite intercept")
        owned = {}
        for feature, (numerator, squared_idf) in self.weights.items():
            if (
                not feature
                or not isfinite(numerator)
                or not isfinite(squared_idf)
                or squared_idf <= 0
            ):
                raise ValueError("Invalid lexical weight")
            owned[feature] = (numerator, squared_idf)
        object.__setattr__(self, "weights", MappingProxyType(owned))

    def score(self, text: str) -> float:
        numerator = norm = 0.0
        for feature in dict.fromkeys(features(text)):
            pair = self.weights.get(feature)
            if pair is not None:
                numerator += pair[0]
                norm += pair[1]
        return self.intercept + numerator / sqrt(norm) if norm else self.intercept

    def export(self, threshold: float) -> bytes:
        """Serialize only model parameters. Keep text and source metadata off device."""
        return json.dumps(
            {
                "format": "subtext-lexical-v1",
                "threshold": threshold,
                "intercept": self.intercept,
                "weights": [[key, *self.weights[key]] for key in sorted(self.weights)],
            },
            separators=(",", ":"),
            allow_nan=False,
        ).encode()


def load_model(raw: bytes) -> tuple[LexicalModel, float]:
    payload: object = json.loads(raw)
    match payload:
        case {
            "format": "subtext-lexical-v1",
            "weights": list() as entries,
            "intercept": intercept,
            "threshold": threshold,
        } if type(intercept) in (int, float) and type(threshold) in (int, float):
            if not isfinite(threshold):
                raise ValueError("Non-finite threshold")
        case _:
            raise ValueError("Invalid model format")
    weights: dict[str, tuple[float, float]] = {}
    for entry in entries:
        match entry:
            case [str() as key, value, norm] if (
                type(value) in (int, float) and type(norm) in (int, float) and key not in weights
            ):
                weights[key] = (float(value), float(norm))
            case _:
                raise ValueError("Invalid or duplicate feature")
    return LexicalModel(float(intercept), weights), float(threshold)

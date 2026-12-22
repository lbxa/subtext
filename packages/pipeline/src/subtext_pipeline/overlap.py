"""Exclude training examples that reproduce reserved passages, before fitting."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256
from unicodedata import normalize

_WORDS = re.compile(r"\w+")
_WIDTH = 12
_STEP = 6


def words(text: str) -> tuple[str, ...]:
    return tuple(_WORDS.findall(normalize("NFKC", text).casefold()))


def content_key(tokens: tuple[str, ...]) -> bytes:
    return sha256(" ".join(tokens).encode()).digest()


@dataclass(frozen=True, slots=True)
class ReservedPassages:
    """Sparse exact shingles. No detection of paraphrases or common ancestry."""

    documents: frozenset[bytes]
    phrases: frozenset[tuple[str, ...]]

    @classmethod
    def from_texts(cls, texts: Iterable[str]) -> ReservedPassages:
        documents: set[bytes] = set()
        phrases: set[tuple[str, ...]] = set()
        for text in texts:
            tokens = words(text)
            if not tokens:
                continue
            documents.add(content_key(tokens))
            for i in range(0, len(tokens) - _WIDTH + 1, _STEP):
                phrases.add(tokens[i : i + _WIDTH])
        if not documents:
            raise ValueError("Cannot reserve an empty corpus")
        return cls(frozenset(documents), frozenset(phrases))

    def overlaps(self, tokens: tuple[str, ...]) -> bool:
        # Index every sixth anchor on the reserved side and scan every anchor
        # on this side. Any common run of 17 normalized words has a match.
        return content_key(tokens) in self.documents or any(
            tokens[i : i + _WIDTH] in self.phrases for i in range(len(tokens) - _WIDTH + 1)
        )

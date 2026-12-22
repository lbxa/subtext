"""Fit a small binary classifier. Only the training process needs scikit-learn."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from subtext_training.lexical import LexicalModel, features


@dataclass(frozen=True, slots=True)
class Example:
    group_id: str
    text: str = field(repr=False)
    is_ai: bool

    def __post_init__(self) -> None:
        if not isinstance(self.group_id, str) or not self.group_id.strip():
            raise ValueError("Missing group ID")
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("Missing text")
        if not isinstance(self.is_ai, bool):
            raise TypeError("Expected a binary label")


def source_weights(rows: Sequence[Example], sources: Sequence[str]) -> tuple[float, ...]:
    """Give each label half the mass of its source, without amplifying rare rows unboundedly."""
    pairs = tuple(zip(sources, (row.is_ai for row in rows), strict=True))
    if not pairs or any(not isinstance(name, str) or not name.strip() for name, _ in pairs):
        raise ValueError("Missing training source")
    totals = Counter(sources)
    counts = Counter(pairs)
    if any(counts[name, opposite] == 0 for name in totals for opposite in (False, True)):
        raise ValueError("Each source must contain both classes")
    return tuple(min(12.0, totals[name] / (2 * counts[name, label])) for name, label in pairs)


def fit(
    rows: Sequence[Example], *, seed: int, sources: Sequence[str] | None = None
) -> LexicalModel:
    """Estimate vocabulary and IDF on a seeded training sample, then fit all rows."""
    if {row.is_ai for row in rows} != {False, True}:
        raise ValueError("Training requires examples of both classes")
    weights_by_row = source_weights(rows, sources) if sources is not None else None

    import numpy as np
    from scipy.sparse import vstack
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import SGDClassifier

    order = np.random.default_rng(seed).permutation(len(rows))
    vectorizer = TfidfVectorizer(
        analyzer=features,
        binary=True,
        min_df=2,
        max_features=120_000,
        dtype=np.float32,
    )
    vectorizer.fit(rows[i].text for i in order[:12_000])
    # Chunk transformation so the temporary raw counts are bounded.
    blocks = [
        vectorizer.transform(row.text for row in rows[start : start + 2048])
        for start in range(0, len(rows), 2048)
    ]
    matrix = vstack(blocks, format="csr")
    del blocks
    classifier = SGDClassifier(
        loss="log_loss",
        alpha=1e-6,
        max_iter=15,
        tol=None,
        average=True,
        class_weight="balanced" if weights_by_row is None else None,
        random_state=seed,
    )
    classifier.fit(matrix, [row.is_ai for row in rows], sample_weight=weights_by_row)
    idf = vectorizer.idf_.astype(np.float64)
    coefficients = classifier.coef_[0] * idf
    weights = {
        term: (float(coefficients[i]), float(idf[i] ** 2))
        for term, i in vectorizer.vocabulary_.items()
    }
    model = LexicalModel(float(classifier.intercept_[0]), weights)
    # Check the portable scorer, including signs and normalization, before export.
    sample = order[:32]
    expected = classifier.decision_function(matrix[sample])
    actual = [model.score(rows[i].text) for i in sample]
    np.testing.assert_allclose(actual, expected, rtol=2e-5, atol=5e-5)
    return model

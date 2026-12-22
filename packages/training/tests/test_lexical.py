import json
from math import sqrt

import pytest
from subtext_training.fit_lexical import Example, fit, source_weights
from subtext_training.lexical import LexicalModel, features, load_model


def test_words_pairs_and_character_features() -> None:
    tokens = tuple(features("I’m 24!"))
    assert tokens[:5] == ("i", "'", "m", "0", "!")
    assert tokens[5:9] == ("i '", "' m", "m 0", "0 !")
    assert tokens[9:] == ("~i '", "~ ' ", "~' m", "~ m ", "~m 0", "~ 0 ", "~0 !")


def test_portable_model_owns_coefficients_and_counts_each_feature_once() -> None:
    weights = {"foo": (4.0, 4.0), "bar": (-1.0, 1.0)}
    model = LexicalModel(-0.5, weights)
    weights.clear()
    assert model.score("Foo foo BAR") == pytest.approx(3 / sqrt(5) - 0.5)
    assert model.score("🛳") == -0.5


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 0, -1])
def test_reject_invalid_normalization(value: float) -> None:
    with pytest.raises(ValueError):
        LexicalModel(0.0, {"bad": (1.0, value)})


def test_export_preserves_inclusive_cutoff_and_sorts_features() -> None:
    model = LexicalModel(-0.5, {"foo": (4.0, 4.0), "bar": (-1.0, 1.0)})
    encoded = model.export(model.score("foo"))
    assert load_model(encoded) == (model, 1.5)
    assert json.loads(encoded) == {
        "format": "subtext-lexical-v1",
        "intercept": -0.5,
        "threshold": 1.5,
        "weights": [["bar", -1.0, 1.0], ["foo", 4.0, 4.0]],
    }


def test_single_class_cannot_train() -> None:
    with pytest.raises(ValueError, match="both classes"):
        fit([Example("one", "Example.", False)], seed=42)


def test_equal_label_mass_within_sources_not_across_them() -> None:
    rows = [Example(str(i), "Sample", y) for i, y in enumerate([True, False, False, True, False])]
    sources = ["a", "a", "a", "b", "b"]
    weights = source_weights(rows, sources)
    sources.clear()
    assert weights == (1.5, 0.75, 0.75, 1.0, 1.0)


def test_source_weights_reject_missing_and_unpaired_metadata() -> None:
    rows = [Example("a", "First", True), Example("b", "Second", False)]
    for names in (["a"], ["a", ""], ["a", "b"], ["a", "a", "a"]):
        with pytest.raises(ValueError):
            source_weights(rows, names)


def test_cap_amplification_for_rare_examples() -> None:
    rows = [Example(str(i), "Sample", i == 0) for i in range(40)]
    assert source_weights(rows, ["only"] * len(rows))[0] == 12


def test_loading_rejects_ambiguous_weights() -> None:
    raw = json.loads(LexicalModel(0.0, {"term": (2, 4)}).export(1.0))
    raw["weights"] *= 2
    with pytest.raises(ValueError, match="duplicate"):
        load_model(json.dumps(raw).encode())

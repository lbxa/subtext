from dataclasses import replace
from pathlib import Path

import pytest
from subtext_training.config import TrainingConfig, load_config

CONFIG = Path(__file__).resolve().parents[3] / "configs" / "training.toml"


def test_training_config():
    assert load_config(CONFIG) == TrainingConfig(
        seed=42, window_sizes=(256, 512), overlap=64, crossing_policy="mask"
    )


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("seed", True),
        ("seed", -1),
        ("seed", 2**32),
        ("window_sizes", ()),
        ("window_sizes", (0, 512)),
        ("window_sizes", (256, 256)),
        ("window_sizes", (256.0,)),
        ("overlap", 256),
        ("overlap", -1),
        ("crossing_policy", "unrecognized"),
    ],
)
def test_invalid_settings(key, value):
    with pytest.raises(ValueError, match=key):
        replace(load_config(CONFIG), **{key: value})

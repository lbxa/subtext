import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TrainingConfig:
    seed: int
    window_sizes: tuple[int, ...]
    overlap: int
    crossing_policy: str

    def __post_init__(self):
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("seed must be an unsigned 32-bit integer")
        sizes = self.window_sizes
        if not sizes or any(type(n) is not int or n < 1 for n in sizes):
            raise ValueError("window_sizes must contain positive token counts")
        if len(set(sizes)) != len(sizes):
            raise ValueError("window_sizes contains duplicate experiments")
        if type(self.overlap) is not int or not 0 <= self.overlap < min(sizes):
            raise ValueError("overlap must be nonnegative and smaller than every window")
        if self.crossing_policy not in ("mask", "soft"):
            raise ValueError("crossing_policy must be mask or soft")


def load_config(path: Path) -> TrainingConfig:
    with path.open("rb") as file:
        settings = tomllib.load(file)
    try:
        if not isinstance(settings.get("window_sizes"), list):
            raise TypeError("window_sizes must be a TOML array")
        settings["window_sizes"] = tuple(settings["window_sizes"])
        return TrainingConfig(**settings)
    except TypeError as error:
        raise ValueError(f"Invalid training settings in {path}: {error}") from error

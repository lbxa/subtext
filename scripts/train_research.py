"""Fit the approved local lexical experiment. Use the external corpus for exclusion only."""

import json
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import polars as pl
from subtext_eval.detection import ScoredDocument, calibrate
from subtext_pipeline.llmtrace import read_english
from subtext_pipeline.overlap import ReservedPassages, content_key, words
from subtext_training.config import load_config
from subtext_training.fit_lexical import Example, fit

DATA = Path("data/research")
TRAIN_HASH = "bbdf445b450ce52daa66195ac04db06c46fdb7899f149797c4b520f401a14f2c"
TEST_HASH = "0b879a39d7a1c1147636f87e8f6a626a46c8e5cdf83a85d0c00a636c1c08e97e"
CALIBRATION_LIMIT = 0.005
LICENCES = frozenset(
    {
        "CC-BY-4.0",
        "Apache-2.0 / MIT model outputs",
        "Apache-2.0",
        "public-domain",
        "PSF-2.0",
        "CC0-1.0",
        "Europarl",
    }
)


def candidates(counts: Counter[str]) -> list[Example]:
    raw = (DATA / "train.parquet").read_bytes()
    if sha256(raw).hexdigest() != TRAIN_HASH:
        raise ValueError("Unrecognized training snapshot")
    frame = pl.read_parquet(BytesIO(raw))
    counts["input"] = frame.height
    unique: dict[bytes, Example] = {}
    conflicts: set[bytes] = set()
    for text, label, source, licence in frame.select(
        "text", "label", "source", "licence"
    ).iter_rows():
        if type(label) is not int or label not in (0, 1) or licence not in LICENCES:
            raise ValueError("Unexpected label or licence in pinned research shard")
        if not isinstance(source, str) or not isinstance(text, str) or not source.strip():
            raise ValueError("Malformed training row")
        if source.startswith("edited-human:"):
            counts["assisted"] += 1
            continue
        tokens = words(text)
        if len(tokens) < 20:
            counts["short"] += 1
            continue
        key = content_key(tokens)
        if key in unique:
            counts["duplicates"] += 1
            if unique[key].is_ai != bool(label):
                conflicts.add(key)
            continue
        unique[key] = Example(key.hex(), text, bool(label))
    counts["conflicting_groups"] = len(conflicts)
    return [row for key, row in unique.items() if key not in conflicts]


def partitions(
    rows: list[Example], reserved: ReservedPassages, counts: Counter[str]
) -> tuple[list[Example], list[Example]]:
    # Reserve about one seventh of human content hashes before fitting any feature.
    calibration: list[Example] = []
    train: list[Example] = []
    for row in rows:
        if reserved.overlaps(words(row.text)):
            counts["external_overlap"] += 1
        elif not row.is_ai and int(row.group_id, 16) % 7 == 0:
            calibration.append(row)
        else:
            train.append(row)
    controls = ReservedPassages.from_texts(row.text for row in calibration)
    clean = [row for row in train if not controls.overlaps(words(row.text))]
    counts["calibration_overlap"] = len(train) - len(clean)
    counts["calibration_human"] = len(calibration)
    counts["train_ai"] = sum(row.is_ai for row in clean)
    counts["train_human"] = len(clean) - counts["train_ai"]
    return clean, calibration


def main() -> None:
    config = load_config(Path("configs/training.toml"))
    reserved = ReservedPassages.from_texts(
        row.text for row in read_english(DATA / "test.jsonl", sha256=TEST_HASH)
    )
    counts: Counter[str] = Counter()
    train, calibration = partitions(candidates(counts), reserved, counts)
    print("Input audit", dict(counts), flush=True)
    if sum(n for key, n in counts.items() if key != "input") != counts["input"]:
        raise ValueError("Training input counts do not reconcile")
    model = fit(train, seed=config.seed)
    scores = [ScoredDocument(row.group_id, False, model.score(row.text)) for row in calibration]
    threshold = calibrate(scores, target_fpr=CALIBRATION_LIMIT)
    serialized = model.export(threshold)
    freeze = {
        "seed": config.seed,
        "training_sha256": TRAIN_HASH,
        "external_sha256": TEST_HASH,
        "counts": dict(counts),
        "train_group_sha256": sha256("".join(row.group_id for row in train).encode()).hexdigest(),
        "calibration_group_sha256": sha256(
            "".join(row.group_id for row in calibration).encode()
        ).hexdigest(),
        "vocabulary": len(model.weights),
        "calibration_target_fpr": CALIBRATION_LIMIT,
        "calibration_flagged": sum(row.score >= threshold for row in scores),
        "threshold": threshold,
        "model_bytes": len(serialized),
        "model_sha256": sha256(serialized).hexdigest(),
        "reference_threshold": 0.0,
    }
    directory = Path("artifacts")
    directory.mkdir(exist_ok=True)
    (directory / "lexical.model").write_bytes(serialized)
    (directory / "freeze.json").write_bytes(json.dumps(freeze, indent=2, sort_keys=True).encode())
    print(json.dumps(freeze, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()

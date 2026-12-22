"""Train the existing portable classifier on human/AI pairs from Wizard Boxer v0.3.1."""

import json
from collections import Counter
from collections.abc import Iterator
from hashlib import sha256
from pathlib import Path

import polars as pl
from reserve_followup import HOLDOUT, verified
from subtext_eval.detection import ScoredDocument, calibrate
from subtext_pipeline.llmtrace import read_english
from subtext_pipeline.overlap import content_key, words
from subtext_training.fit_lexical import Example, fit
from train_research import DATA, TEST_HASH

PAIRED = DATA / "paired"
OUT = Path("runs/matched")
MANIFEST = "a19deb96963ea4f375b83d7735253b6b966806cfdbba4ce8e09acb8c2e7cc5e4"
VALID = "478c91dc43e07024388853e87cddac4e1cf347e3d93f4ade00f3b48c69d66910"
HUMAN = (
    "splits_v2/train",
    "splits_v2/pes2o_abs_train",
    "mirrors_v2/round1_mined_human",
    "mirrors_v2/round2_mined_human",
    "mirrors_v2/v3_r1_mined_human",
)
GENERATED = (
    "round0_fresh",
    "round0_cont",
    "round1_mined_mirrors",
    "round2_mined_mirrors",
    "round2_pes2o_abs_fresh",
    "v3_scholarly_train",
    "v3_r1_mined_acad_mirrors",
    "v3_r1_mined_other_mirrors",
)
CONTROLS = ("splits_v2/dev", "splits_v2/pes2o_abs_dev")
HELD = ("mirrors_v2/heldout_fresh", "mirrors_v2/heldout_cont")


def read(stem: str) -> pl.DataFrame:
    meta = json.load(verified(PAIRED / "manifest.json", MANIFEST))["files"][stem + ".parquet"]
    frame = pl.read_parquet(verified(PAIRED / (stem + ".parquet"), meta["sha256"]))
    if len(frame) != meta["rows"] or frame["id"].n_unique() != len(frame):
        raise ValueError(f"Incomplete or duplicated data in {stem}")
    return frame


def humans(stems: tuple[str, ...]) -> Iterator[tuple[str, str]]:
    for stem in stems:
        yield from read(stem).select("id", "text").iter_rows()


def pairs() -> Iterator[tuple[str, str, str, str]]:
    originals = dict(humans(HUMAN))
    for stem in GENERATED:
        frame = read("mirrors_v2/" + stem)
        for doc, parent, text, human, mode, label in frame.select(
            "id", "source_id", "text", "human_text", "mode", "soft_label"
        ).iter_rows():
            if (
                mode not in {"fresh", "continuation", "scholarly"}
                or label != 1
                or parent not in originals
            ):
                raise ValueError("Expected paired direct generation")
            # For continuation data the human target is the corresponding suffix.
            yield parent, human or originals[parent], doc, text


class Reserved:
    """Use in-memory hash fingerprints to keep the 100k-document index small.

    The same process builds and queries the index. A collision can only exclude
    an extra training group. Exact document matches use the full content key.
    """

    def __init__(self) -> None:
        self.exact: set[bytes] = set()
        self.phrases: set[int] = set()

    def add(self, text: str) -> None:
        tokens = words(text)
        self.exact.add(content_key(tokens))
        self.phrases.update(hash(tokens[i : i + 12]) for i in range(0, len(tokens) - 11, 6))

    def overlaps(self, text: str) -> bool:
        tokens = words(text)
        return (
            not tokens
            or content_key(tokens) in self.exact
            or any(hash(tokens[i : i + 12]) in self.phrases for i in range(len(tokens) - 11))
        )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / "weights.model").exists():
        raise FileExistsError("Keep the frozen model intact")
    reserved = Reserved()
    for file, digest in (
        ("test.jsonl", TEST_HASH),
        ("reserve/train.jsonl", HOLDOUT),
        ("reserve/valid.jsonl", VALID),
    ):
        for doc in read_english(DATA / file, sha256=digest):
            reserved.add(doc.text)
    held_ids = set()
    for stem in HELD:
        for parent, text in read(stem).select("source_id", "text").iter_rows():
            held_ids.add(parent)
            reserved.add(text)
    for key, text in humans(("splits_v2/golden",)):
        held_ids.add(key)
        reserved.add(text)
    controls = []
    for key, text in humans(CONTROLS):
        if key not in held_ids and not reserved.overlaps(text):
            controls.append(Example(key, text, False))
            reserved.add(text)
    print("Calibration controls", len(controls), flush=True)
    excluded = set(held_ids)
    excluded.update(r.group_id for r in controls)
    samples = list(pairs())
    for parent, human, _, generated in samples:
        if reserved.overlaps(human) or reserved.overlaps(generated):
            excluded.add(parent)
    rows = []
    for parent, human, name, text in samples:
        if parent not in excluded:
            rows.extend([Example(parent, human, False), Example(name, text, True)])
    audit = Counter(r.group_id for r in rows if not r.is_ai)
    print("Training", len(rows) // 2, "pairs", len(audit), "unique parents", flush=True)
    del reserved, samples
    model = fit(rows, seed=42)
    scores = [ScoredDocument(r.group_id, False, model.score(r.text)) for r in controls]
    cutoffs = {str(rate): calibrate(scores, target_fpr=rate) for rate in (0.005, 0.001)}
    payload = model.export(cutoffs["0.005"])
    summary = {
        "manifest": MANIFEST,
        "model": sha256(payload).hexdigest(),
        "model_bytes": len(payload),
        "seed": 42,
        "pairs": len(rows) // 2,
        "parents": len(audit),
        "controls": len(scores),
        "cutoffs": cutoffs,
        "primary": 0.005,
        "train_ids": sha256(json.dumps([r.group_id for r in rows]).encode()).hexdigest(),
        "control_ids": sha256(json.dumps([r.group_id for r in controls]).encode()).hexdigest(),
    }
    (OUT / "weights.model").write_bytes(payload)
    (OUT / "freeze.json").write_bytes(json.dumps(summary, indent=2).encode())
    print(summary)


if __name__ == "__main__":
    main()

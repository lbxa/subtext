"""Fit research-only lexical variants without overwriting the first detector."""

import argparse
import json
from collections import Counter
from collections.abc import Iterator
from hashlib import sha256
from pathlib import Path

import polars as pl
from prepare_mage import parse_row
from reserve_followup import OUT, mage, verified
from subtext_eval.detection import ScoredDocument, calibrate, evaluate
from subtext_pipeline.llmtrace import read_english
from subtext_pipeline.overlap import ReservedPassages, content_key, words
from subtext_training.contrast import Recipe, Record, Split, partition
from subtext_training.fit_lexical import Example, fit
from train_research import DATA, TEST_HASH, TRAIN_HASH, candidates, partitions

CACHE = Path("scratch/gpt-base.parquet")


def prepare_gpt() -> None:
    counts: Counter[str] = Counter()
    blocked = ReservedPassages.from_texts(
        row.text for row in read_english(DATA / "test.jsonl", sha256=TEST_HASH)
    )
    rows, controls = partitions(candidates(counts), blocked, counts)
    source = pl.read_parquet(
        verified(DATA / "train.parquet", TRAIN_HASH),
        columns=["text", "source", "method", "generator"],
    ).unique(subset=["text"], keep="first", maintain_order=True)
    data = pl.DataFrame(
        [
            (r.group_id, r.text, r.is_ai, stage)
            for stage, pool in (("train", rows), ("calibration", controls))
            for r in pool
        ],
        schema=["key", "text", "ai", "part"],
        orient="row",
    )
    data.join(source, on="text", how="left", maintain_order="left").write_parquet(CACHE)


def records() -> Iterator[Record]:
    frame = pl.read_parquet(CACHE)
    freeze = json.loads(Path("artifacts/freeze.json").read_bytes())
    for stage in ("train", "calibration"):
        keys = frame.filter(pl.col("part") == stage)["key"]
        if sha256("".join(keys).encode()).hexdigest() != freeze[f"{stage}_group_sha256"]:
            raise ValueError("Mismatch with the original partition")
    for key, text, ai, stage, source, method, generator in frame.iter_rows():
        if stage not in ("train", "calibration") or content_key(words(text)).hex() != key:
            raise ValueError("Unexpected training record")
        yield Record.from_metadata(
            Example(key, text, ai), (source, method, generator), calibration=stage == "calibration"
        )


def augment(
    rows: tuple[Record, ...], controls: tuple[Example, ...]
) -> tuple[list[Record], tuple[Example, ...]]:
    """Never fit on MAGE validation. Use full human controls and screen both training sources."""
    dev = pl.read_parquet(OUT / "development.parquet").filter(pl.col("pool") != "gpt")
    held = ReservedPassages.from_texts(dev["text"])
    kept = [r for r in rows if not held.overlaps(words(r.example.text))]
    keys = {r.example.group_id for r in kept}
    sources = read_english(DATA / "test.jsonl", sha256=TEST_HASH)
    other = ReservedPassages.from_texts(r.text for r in (*controls, *sources))
    # One record per normalized document. Drop conflicts rather than adopting
    # the label of whichever duplicate came first.
    pool: dict[str, Record] = {}
    conflicts: set[str] = set()
    for raw in mage("train").iter_rows():
        text, ai, domain, kind = parse_row(*raw)
        tokens = words(text)
        key = content_key(tokens).hex()
        if key in pool and pool[key].example.is_ai != ai:
            conflicts.add(key)
        if len(tokens) < 20 or key in keys or key in pool:
            continue
        if kind == "continuation" and int(key, 16) % 10:
            continue
        if held.overlaps(tokens) or other.overlaps(tokens):
            continue
        pool[key] = Record(Example(key, text, ai), "mage-" + domain, "", kind, False)
    kept.extend(r for k, r in pool.items() if k not in conflicts)
    extra = tuple(
        Example(key, text, False)
        for key, text in dev.filter(pl.col("pool") == "cal").select("id", "text").iter_rows()
    )
    return kept, controls + extra


def run(split: Split, recipe: Recipe, *, add_mage: bool) -> None:
    if add_mage and (split != "transfer" or recipe != "balanced"):
        raise ValueError("Use MAGE only in the balanced transfer experiment")
    label = f"{split}-{recipe}" + ("-mage" if add_mage else "")
    directory = OUT / label
    directory.mkdir(parents=True, exist_ok=True)
    if (directory / "weights.model").exists():
        raise FileExistsError("Preserve frozen results. Choose a fresh run directory.")
    part = partition(records(), split=split, recipe=recipe)
    train = list(part.train)
    controls = part.controls
    if part.evaluation:
        held = ReservedPassages.from_texts(r.example.text for r in part.evaluation)
        train = [r for r in train if not held.overlaps(words(r.example.text))]
    if add_mage:
        train, controls = augment(part.train, controls)
    print(label, len(train), len(controls), len(part.evaluation), flush=True)
    rows = tuple(r.example for r in train)
    sources = tuple(r.domain for r in train) if recipe == "balanced" else None
    model = fit(rows, seed=42, sources=sources)
    scores = [ScoredDocument(r.group_id, False, model.score(r.text)) for r in controls]
    threshold = calibrate(scores, target_fpr=0.005)
    raw = model.export(threshold)
    meta = {
        "recipe": label,
        "seed": 42,
        "n": len(rows),
        "cal": len(scores),
        "rate": 0.005,
        "threshold": threshold,
        "cal_fp": sum(c.score >= threshold for c in scores),
        "hash": sha256(raw).hexdigest(),
        "size": len(raw),
        "train": sha256("".join(r.group_id for r in rows).encode()).hexdigest(),
        "calibration": sha256("".join(r.group_id for r in controls).encode()).hexdigest(),
    }
    (directory / "weights.model").write_bytes(raw)
    (directory / "freeze.json").write_bytes(json.dumps(meta, indent=2).encode())
    print("Frozen", meta, flush=True)
    if not part.evaluation:
        return
    direct, rewrites = [], []
    with (directory / "predictions.jsonl").open("xb") as stream:
        for row in part.evaluation:
            doc = row.example
            scored = ScoredDocument(doc.group_id, doc.is_ai, model.score(doc.text))
            if not row.method:
                direct.append(scored)
            if not doc.is_ai or row.method:
                rewrites.append(scored)
            record = {
                "id": doc.group_id,
                "score": scored.score,
                "ai": doc.is_ai,
                "source": row.domain,
                "edited": bool(row.method),
            }
            stream.write(json.dumps(record, allow_nan=False).encode() + b"\n")
    report = {"direct": evaluate(direct, threshold=threshold)}
    if any(r.is_ai for r in rewrites):
        report["rewritten"] = evaluate(rewrites, threshold=threshold)
    (directory / "report.json").write_bytes(json.dumps(report, indent=2).encode())
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("prepare", "generator", "source", "transfer"))
    parser.add_argument("recipe", choices=("original", "direct", "balanced", "mixed"), nargs="?")
    parser.add_argument("--mage", action="store_true")
    args = parser.parse_args()
    if args.split == "prepare":
        prepare_gpt()
    elif args.recipe:
        run(args.split, args.recipe, add_mage=args.mage)
    else:
        parser.error("Missing training recipe")

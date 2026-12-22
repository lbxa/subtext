"""Score frozen compact classifiers. Keep text and all individual scores local."""

import json
from hashlib import sha256
from pathlib import Path

import polars as pl
from matched import HELD, OUT, read
from subtext_training.lexical import load_model

BASE = Path("runs/followup")
PATHS = {"matched": OUT / "weights.model", "baseline": Path("artifacts/lexical.model")}


def freeze_info() -> dict:
    info = json.loads((OUT / "freeze.json").read_bytes())
    base = json.loads((BASE / "cutoffs.json").read_bytes())["models"]["baseline"]
    for name, expected in (("matched", info["model"]), ("baseline", base)):
        if sha256(PATHS[name].read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed weights for {name}")
    return info


def corpus() -> pl.DataFrame:
    rows = [
        (key, text, "human", domain, key)
        for key, text, domain in read("splits_v2/golden").select("id", "text", "domain").iter_rows()
    ]
    for stem in HELD:
        source = read(stem)
        if not (source["soft_label"] == 1).all():
            raise ValueError("Expected fully generated text")
        rows.extend(
            (key, text, "ai", f"{mode}/{generator}", parent)
            for key, text, mode, parent, generator in source.select(
                "id", "text", "mode", "source_id", "model"
            ).iter_rows()
        )
    return pl.DataFrame(rows, schema=["id", "text", "label", "domain", "topic"], orient="row")


def panel(name: str) -> pl.DataFrame:
    if name == "paired":
        return corpus()
    path = BASE if name in ("historical", "confirmation") else OUT
    return pl.read_parquet(path / f"{name}.parquet")


def reference_sample() -> pl.DataFrame:
    """Select before reading any scores. Every distinct human text has equal weight."""
    data = corpus()
    human = data.filter(pl.col("label") == "human").unique(
        subset=["text"], keep="first", maintain_order=True
    )
    hashes = [sha256(text.encode()).digest() for text in human["text"]]
    selection = human[sorted(range(len(hashes)), key=hashes.__getitem__)[:10_000]]
    ai = data.filter(pl.col("label") == "ai")
    if len(selection) != 10_000 or len(ai) != 977:
        raise ValueError("Unexpected corpus sample")
    return pl.concat([selection, ai])


def main() -> None:
    info = freeze_info()
    for name, path in PATHS.items():
        model, threshold = load_model(path.read_bytes())
        if name == "matched" and threshold != info["cutoffs"]["0.005"]:
            raise ValueError("Incorrect exported threshold")
        for split in ("final", "historical", "confirmation", "paired"):
            if name == "baseline" and split in {"historical", "confirmation"}:
                continue
            dest = OUT / f"{split}-{name}.jsonl"
            if dest.exists():
                continue
            frame = panel(split)
            if frame["id"].n_unique() != len(frame):
                raise ValueError("Duplicate keys")
            records = []
            for key, text in frame.select("id", "text").iter_rows():
                records.append({"id": key, "score": model.score(text)})
                if len(records) % 25000 == 0:
                    print(name, split, len(records), flush=True)
            with dest.open("xb") as f:
                for row in records:
                    f.write(json.dumps(row, allow_nan=False).encode() + b"\n")
            print(dest, len(records), flush=True)
            del frame, records


if __name__ == "__main__":
    main()

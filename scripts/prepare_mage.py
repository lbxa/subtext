"""Create the new development and calibration pools. MAGE uses 1 for human."""

from collections import Counter
from hashlib import sha256
from pathlib import Path

import polars as pl
from reserve_followup import OUT, mage
from subtext_pipeline.overlap import ReservedPassages, content_key, words


def parse_row(text: str, label: int, source: str) -> tuple[str, bool, str, str]:
    if label == 1 and source.endswith("_human"):
        return text, False, source.removesuffix("_human"), "human"
    if label == 0 and "_machine_" in source:
        name, detail = source.split("_machine_", 1)
        kind = detail.split("_", 1)[0]
        if name and kind in {"continuation", "specified", "topical"}:
            return text, True, name, kind
    raise ValueError("MAGE label and source disagree")


def main() -> None:
    source = Path("scratch/gpt-base.parquet")
    frame = pl.read_parquet(source)
    controls = frame.filter(pl.col("part") == "calibration")
    samples = [
        (key, text, False, origin, "gpt", "human")
        for key, text, origin in controls.select("key", "text", "source").iter_rows()
        if int(key, 16) % 4 == 0
    ]
    counts: Counter[tuple[str, str]] = Counter()
    candidates = []
    keys = set()
    for raw in mage("valid").iter_rows():
        text, ai, domain, kind = parse_row(*raw)
        tokens = words(text)
        key = content_key(tokens).hex()
        if len(tokens) >= 20 and key not in keys:
            keys.add(key)
            candidates.append((key, text, ai, domain, kind))
    for key, text, ai, domain, kind in sorted(candidates):
        if ai:
            group = "dev_ai"
            cap = 400
        elif int(key, 16) % 3 == 0:
            group = "dev_human"
            cap = 400
        else:
            group = "cal"
            cap = 1000
        if counts[group, domain] < cap:
            counts[group, domain] += 1
            samples.append((key, text, ai, domain, group, kind))
    # Drop development rows sharing a passage with a calibration row.
    reserved = ReservedPassages.from_texts(
        text for _, text, _, _, pool, _ in samples if pool in {"gpt", "cal"}
    )
    samples = [
        r for r in samples if not r[4].startswith("dev_") or not reserved.overlaps(words(r[1]))
    ]
    df = pl.DataFrame(samples, schema=["id", "text", "ai", "domain", "pool", "kind"], orient="row")
    if df["id"].n_unique() != len(samples):
        raise ValueError("Duplicate control ID")
    OUT.mkdir(exist_ok=True, parents=True)
    df.write_parquet(OUT / "development.parquet")
    print(df.group_by("pool", "kind").len().sort("pool").rows())
    print(sha256("".join(df["id"]).encode()).hexdigest())


if __name__ == "__main__":
    main()

"""Prepare common human calibration examples for the matched-pair ensembles."""

import polars as pl
from matched import HELD, OUT, Reserved, humans, pairs
from score_matched import BASE
from subtext_pipeline.llmtrace import read_english
from train_research import DATA, TEST_HASH


def main() -> None:
    protected = Reserved()
    for row in read_english(DATA / "test.jsonl", sha256=TEST_HASH):
        protected.add(row.text)
    for text in pl.read_parquet("scratch/gpt-base.parquet").filter(pl.col("part") == "train")[
        "text"
    ]:
        protected.add(text)
    for _, human, _, generated in pairs():
        protected.add(human)
        protected.add(generated)
    for _, text in humans(HELD + ("splits_v2/golden",)):
        protected.add(text)
    frame = pl.read_parquet(BASE / "development.parquet").filter(
        pl.col("pool").is_in(["gpt", "cal"])
    )
    if frame["ai"].any() or frame["id"].n_unique() != len(frame):
        raise ValueError("Expected distinct human calibration records")
    kept = []
    for text in frame["text"]:
        kept.append(not protected.overlaps(text))
        if kept[-1]:
            protected.add(text)
    filtered = frame.filter(pl.Series(kept))
    print(len(filtered), "controls")
    filtered.write_parquet(OUT / "controls.parquet")


if __name__ == "__main__":
    main()

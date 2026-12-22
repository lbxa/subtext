"""Run an additional comparison on a fixed subset of the paired corpus."""

import argparse
from hashlib import sha256

import polars as pl
from compare_followup import save
from eval_matched import FROZEN, LOCK, report
from score_matched import OUT, PATHS, freeze_info, reference_sample


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "report"))
    args = parser.parse_args()
    freeze_info()
    if sha256(LOCK.read_bytes()).hexdigest() != FROZEN:
        raise ValueError("Expected the original, frozen comparison")
    frame = reference_sample()
    file = OUT / "sample.parquet"
    if args.action == "prepare":
        frame.write_parquet(file)
        for name in PATHS:
            scores = pl.read_ndjson(OUT / f"paired-{name}.jsonl")
            frame.select("id").join(scores, on="id", how="left", validate="1:1").write_ndjson(
                OUT / f"sample-{name}.jsonl"
            )
        print(len(frame))
        return
    if not pl.read_parquet(file).equals(frame):
        raise ValueError("Unexpected sample rows")
    save(
        OUT / "sample.json",
        {
            "freeze_sha256": FROZEN,
            "ids_sha256": sha256("".join(frame["id"]).encode()).hexdigest(),
            **report("sample"),
        },
    )


if __name__ == "__main__":
    main()

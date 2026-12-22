"""Screen LLMTrace validation against prior topics and local model development pools."""

from collections.abc import Iterator

import polars as pl
from matched import CONTROLS, HELD, HUMAN, OUT, VALID, humans, pairs
from reserve_followup import HOLDOUT, screen, training_texts
from subtext_pipeline.llmtrace import read_english
from train_research import DATA, TEST_HASH


def pool() -> Iterator[str]:
    yield from training_texts()
    for _, text in humans(HUMAN + CONTROLS + HELD + ("splits_v2/golden",)):
        yield text
    for _, human, _, generated in pairs():
        yield human
        yield generated


def main() -> None:
    previous = read_english(DATA / "test.jsonl", sha256=TEST_HASH) + read_english(
        DATA / "reserve/train.jsonl", sha256=HOLDOUT
    )
    fresh = read_english(DATA / "reserve/valid.jsonl", sha256=VALID)
    retained = screen(previous, fresh, pool(), VALID, OUT)
    records = [
        (r.document_id, r.text, r.label, r.domain, r.topic_id)
        for r in fresh
        if r.document_id in retained and r.label != "mixed"
    ]
    frame = pl.DataFrame(records, schema=["id", "text", "label", "domain", "topic"], orient="row")
    frame.write_parquet(OUT / "final.parquet")
    print("Final binary documents", len(frame))


if __name__ == "__main__":
    main()

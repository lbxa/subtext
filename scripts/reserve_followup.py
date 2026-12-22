"""Seal unseen English topics before fitting. No LLMTrace labels enter model selection."""

import json
from collections import Counter, defaultdict
from collections.abc import Iterator
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import polars as pl
from subtext_pipeline.llmtrace import TraceDocument, read_english
from subtext_pipeline.overlap import ReservedPassages, content_key, words
from train_research import DATA, TEST_HASH, TRAIN_HASH

HOLDOUT = "1bb15183e4156365cb67c870052730ea3691c30a6a975dfe3e25554688048b84"
MAGE = {
    "train": "07b95008964d6be412aa764aa1e515d652c345305cebc522a7612c6015ba373a",
    "valid": "005e200957a4da551c8ac37079f43811db9c32f5141e3bdabb1caa257588691f",
}
OUT = Path("runs/followup")


def verified(path: Path, digest: str) -> BytesIO:
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected research file {path}")
    return BytesIO(raw)


def mage(split: str) -> pl.DataFrame:
    frame = pl.read_csv(verified(DATA / "mage" / f"{split}.csv", MAGE[split]))
    if frame.columns != ["text", "label", "src"] or any(frame.null_count().row(0)):
        raise ValueError("Unexpected MAGE schema")
    return frame


def training_texts() -> Iterator[str]:
    # Screen the entire approved pool, even if the fit later uses only part of it.
    yield from pl.read_parquet(verified(DATA / "train.parquet", TRAIN_HASH), columns=["text"])[
        "text"
    ]
    for split in MAGE:
        yield from mage(split)["text"]


def screen(
    previous: tuple[TraceDocument, ...],
    fresh: tuple[TraceDocument, ...],
    pool: Iterator[str],
    digest: str,
    dest: Path,
) -> set[str]:
    previous_topics = {doc.topic_id for doc in previous}
    previous_passages = ReservedPassages.from_texts(doc.text for doc in previous)
    topics = {doc.topic_id for doc in fresh}
    excluded = topics & previous_topics
    audit = Counter({"topics": len(topics), "previous_topics": len(excluded)})
    # Invert the index so memory scales with the smaller evaluation file.
    exact: dict[bytes, set[str]] = defaultdict(set)
    phrases: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for doc in fresh:
        if doc.topic_id in excluded:
            continue
        tokens = words(doc.text)
        if not tokens or previous_passages.overlaps(tokens):
            excluded.add(doc.topic_id)
            audit["old_passage_or_empty"] += 1
            continue
        exact[content_key(tokens)].add(doc.topic_id)
        for i in range(0, len(tokens) - 11, 6):
            phrases[tokens[i : i + 12]].add(doc.topic_id)
    del previous_passages
    start = len(excluded)
    print("Screening the training and calibration pools", flush=True)
    for index, text in enumerate(pool, 1):
        tokens = words(text)
        excluded.update(exact.get(content_key(tokens), ()))
        for i in range(len(tokens) - 11):
            if hit := phrases.get(tokens[i : i + 12]):
                excluded.update(hit)
        if index % 100000 == 0:
            print(index, "scanned", flush=True)
    audit["training_or_development_overlap"] = len(excluded) - start
    documents = [doc.document_id for doc in fresh if doc.topic_id not in excluded]
    if not documents:
        raise ValueError("No independent topics remain")
    audit["retained_topics"] = len(topics - excluded)
    audit["retained_documents"] = len(documents)
    manifest = {"file": digest, "counts": dict(audit), "documents": documents}
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "reserve.json").write_bytes(json.dumps(manifest, sort_keys=True).encode())
    print(audit)
    return set(documents)


def main() -> None:
    previous = read_english(DATA / "test.jsonl", sha256=TEST_HASH)
    fresh = read_english(DATA / "reserve/train.jsonl", sha256=HOLDOUT)
    screen(previous, fresh, training_texts(), HOLDOUT, OUT)


if __name__ == "__main__":
    main()

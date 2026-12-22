"""Measure any-mark errors when LLMTrace documents are broken into eligible paragraphs."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from subtext_pipeline.llmtrace import read_english
from subtext_training.lexical import load_model


def eligible(block: str) -> bool:
    return len(block.split(maxsplit=49)) >= 50 and len(block.encode("utf-16-le")) <= 64_000


def main() -> None:
    freeze = json.loads(Path("artifacts/freeze.json").read_bytes())
    raw = Path("artifacts/lexical.model").read_bytes()
    model, threshold = load_model(raw)
    if freeze["model_sha256"] != sha256(raw).hexdigest() or freeze["threshold"] != threshold:
        raise ValueError("Frozen model mismatch")
    documents = read_english(Path("data/research/test.jsonl"), sha256=freeze["external_sha256"])
    # A newline is only a proxy for a paragraph. These are not observed HTML boundaries.
    counts: dict[str, dict[str, Counter[str]]] = {
        view: {label: Counter() for label in ("human", "ai", "mixed")}
        for view in ("one_block", "line_breaks")
    }
    for doc in documents:
        for view, outputs in counts.items():
            blocks = [doc.text] if view == "one_block" else doc.text.splitlines()
            scores = [model.score(s) for block in blocks if eligible(s := block.strip())]
            summary = outputs[doc.label]
            summary["documents"] += 1
            summary["scanned_blocks"] += len(scores)
            summary["skipped_documents"] += not scores
            summary["eligible_documents"] += bool(scores)
            summary["flagged_documents"] += any(score >= threshold for score in scores)

    replay = json.loads(Path("runs/chrome-replay.json").read_bytes())
    if (
        replay["ok"] is not True
        or replay["model_sha256"] != freeze["model_sha256"]
        or replay["test_sha256"] != freeze["external_sha256"]
        or replay["threshold"] != threshold
        or replay["eligible"] != sum(c["eligible_documents"] for c in counts["one_block"].values())
        or replay["chrome_positive"]
        != sum(c["flagged_documents"] for c in counts["one_block"].values())
    ):
        raise ValueError("Worker replay disagrees with the one-block analysis")
    report = {
        "model_sha256": freeze["model_sha256"],
        "test_sha256": freeze["external_sha256"],
        "threshold": threshold,
        "views": counts,
    }
    Path("runs/paragraphs.json").write_bytes(json.dumps(report, indent=2, sort_keys=True).encode())
    print(json.dumps(counts))


if __name__ == "__main__":
    main()

"""Score the same English LLMTrace documents with either frozen research detector."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from subtext_eval.transfer import Prediction, transfer_report
from subtext_pipeline.llmtrace import TraceDocument, read_english
from subtext_training.lexical import load_model

DATA_HASH = "0b879a39d7a1c1147636f87e8f6a626a46c8e5cdf83a85d0c00a636c1c08e97e"


def predict(rows: tuple[TraceDocument, ...], target: Path) -> float:
    raw = Path("artifacts/lexical.model").read_bytes()
    freeze = json.loads(Path("artifacts/freeze.json").read_bytes())
    model, threshold = load_model(raw)
    if (
        freeze["external_sha256"] != DATA_HASH
        or freeze["model_sha256"] != sha256(raw).hexdigest()
        or freeze["threshold"] != threshold
    ):
        raise ValueError("Frozen artifact mismatch")
    with target.open("xb") as stream:
        for row in rows:
            record = {"document_id": row.document_id, "score": model.score(row.text)}
            stream.write(json.dumps(record, allow_nan=False).encode() + b"\n")
    return threshold


def align(path: Path, rows: tuple[TraceDocument, ...]) -> tuple[Prediction, ...]:
    documents = {row.document_id: row for row in rows}
    predictions: list[Prediction] = []
    with path.open("rb") as stream:
        for raw in stream:
            match json.loads(raw):
                case {"document_id": str() as identifier, "score": score} if (
                    type(score) in (int, float) and identifier in documents
                ):
                    doc = documents.pop(identifier)
                    predictions.append(
                        Prediction(
                            identifier,
                            doc.label,
                            doc.domain,
                            doc.topic_id,
                            len(doc.text.split()),
                            float(score),
                        )
                    )
                case _:
                    raise ValueError("Malformed, duplicate or unexpected score")
    if documents:
        raise ValueError("Incomplete scores")
    return tuple(predictions)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("lexical", "reference"))
    args = parser.parse_args()
    rows = read_english(Path("data/research/test.jsonl"), sha256=DATA_HASH)
    directory = Path("runs")
    directory.mkdir(exist_ok=True)
    scores = directory / f"{args.model}.jsonl"
    if args.model == "lexical":
        freeze = json.loads(Path("artifacts/freeze.json").read_bytes())
        threshold = predict(rows, scores)
        model_hash = freeze["model_sha256"]
    else:
        # Predeclared equal-logit boundary. No labels from this corpus enter calibration.
        threshold = 0.0
        model_hash = "7614677d23d9f15595fe0b1a0a824260039a78bf05a62400fdde1724150f5ec9"
        summary = json.loads((directory / "reference-timing.json").read_bytes())
        if (
            summary["test_sha256"] != DATA_HASH
            or summary["predictions_sha256"] != sha256(scores.read_bytes()).hexdigest()
            or summary["model_sha256"] != model_hash
            or summary["documents"] != len(rows)
        ):
            raise ValueError("Reference predictions do not match the pinned comparison")
    aligned = align(scores, rows)
    report = transfer_report(
        aligned,
        expected_ids=frozenset(doc.document_id for doc in rows),
        threshold=threshold,
    )
    report.update(
        model=args.model,
        model_sha256=model_hash,
        scores_sha256=sha256(scores.read_bytes()).hexdigest(),
        test_sha256=DATA_HASH,
    )
    (directory / f"{args.model}-report.json").write_bytes(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False).encode()
    )
    print(json.dumps(report["binary"], sort_keys=True))
    print(json.dumps(report["mixed"], sort_keys=True))


if __name__ == "__main__":
    main()

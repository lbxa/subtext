"""Cross-check the reports and resample whole test topics for a paired AUROC interval."""

import json
from hashlib import sha256
from pathlib import Path

import numpy as np
from score_research import DATA_HASH, align
from sklearn.metrics import confusion_matrix, roc_auc_score
from subtext_pipeline.llmtrace import read_english


def main() -> None:
    documents = read_english(Path("data/research/test.jsonl"), sha256=DATA_HASH)
    binary = [doc for doc in documents if doc.label != "mixed"]
    truth = np.array([doc.label == "ai" for doc in binary])
    topics, index = np.unique([doc.topic_id for doc in binary], return_inverse=True)
    scores = {}
    auc = {}
    for name in ("lexical", "reference"):
        path = Path(f"runs/{name}.jsonl")
        report = json.loads(Path(f"runs/{name}-report.json").read_bytes())
        if report["test_sha256"] != DATA_HASH or (
            sha256(path.read_bytes()).hexdigest() != report["scores_sha256"]
        ):
            raise ValueError(f"Inconsistent data or predictions for {name}")
        by_id = {row.document_id: row.score for row in align(path, documents)}
        values = np.array([by_id[doc.document_id] for doc in binary])
        scores[name] = values
        matrix = confusion_matrix(truth, values >= report["threshold"])
        measured = report["binary"]
        counts = ("true_negative", "false_positive", "false_negative", "true_positive")
        if list(matrix.ravel()) != [measured[k] for k in counts]:
            raise ValueError(f"Confusion matrix mismatch for {name}")
        auc[name] = float(roc_auc_score(truth, values))
        if abs(auc[name] - measured["auroc"]) > 1e-10:
            raise ValueError(f"AUROC mismatch for {name}")

    seed = 42
    rng = np.random.default_rng(seed)
    differences = []
    for _ in range(2000):
        draw = rng.integers(0, len(topics), size=len(topics))
        weights = np.bincount(draw, minlength=len(topics))[index]
        candidate = roc_auc_score(truth, scores["lexical"], sample_weight=weights)
        reference = roc_auc_score(truth, scores["reference"], sample_weight=weights)
        differences.append(candidate - reference)
    result = {
        "test_sha256": DATA_HASH,
        "binary_documents": len(binary),
        "binary_topics": len(topics),
        "seed": seed,
        "replicates": len(differences),
        "auroc": auc,
        "difference": auc["lexical"] - auc["reference"],
        "paired_topic_interval_95": np.quantile(differences, [0.025, 0.975]).tolist(),
    }
    Path("runs/comparison.json").write_bytes(json.dumps(result, indent=2, allow_nan=False).encode())
    print(json.dumps(result))


if __name__ == "__main__":
    main()

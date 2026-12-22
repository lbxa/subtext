"""Resample whole topics in pairs and publish aggregate counts, never per-document scores."""

import json
from hashlib import sha256

import numpy as np
import polars as pl
from compare_followup import FROZEN, OUT, PANELS, aligned, parse_detector
from sklearn.metrics import roc_curve
from subtext_eval.human_controls import upper_95

N_BOOTSTRAP = 2000


def summarize(panel: str) -> dict[str, object]:
    frozen = FROZEN.read_bytes()
    info = json.loads(frozen)
    report = json.loads((OUT / f"{panel}-report.json").read_bytes())
    if sha256(frozen).hexdigest() != report["freeze_sha256"]:
        raise ValueError("Unknown operating points")
    frame = pl.read_parquet(OUT / f"{panel}.parquet")
    ids = frame["id"].to_list()
    data = aligned(panel, ids)
    lengths = [len(row.split()) for row in frame["text"]]
    ai = frame["label"].to_numpy() == "ai"
    names = list(info["detectors"])
    flagged = []
    summary = {}
    for name in names:
        model = parse_detector(info["detectors"][name])
        scores = np.array([model.score(data[key], n) for key, n in zip(ids, lengths, strict=True)])
        detected = scores >= model.threshold
        flagged.append(detected)
        measured = report["results"][name]
        actual = measured["binary"]
        if (
            detected[ai].sum() != actual["true_positive"]
            or detected[~ai].sum() != actual["false_positive"]
        ):
            raise ValueError("Prediction counts disagree with report")
        x, y, _ = roc_curve(ai, scores)
        summary[name] = {
            **actual,
            "upper_95": upper_95(actual["false_positive"], int((~ai).sum())),
            "roc_recall_at_one_percent": float(max(y[x <= 0.01])),
            "eligible": measured["at_least_50_words"],
            "by_words": measured["by_words"],
            "by_domain": measured["by_domain"],
        }
    return paired_intervals(frame, summary, flagged)


def paired_intervals(frame: pl.DataFrame, summary: dict, flagged: list) -> dict:
    """Resample full topics and compare every operating point to the same baseline."""
    names = list(summary)
    ai = frame["label"].to_numpy() == "ai"
    topics, groups = np.unique(frame["topic"].to_numpy(), return_inverse=True)
    # Draw one index vector per replicate for every model and both classes.
    rng = np.random.default_rng(42)
    deltas = np.empty((N_BOOTSTRAP, 2, len(names)))
    delta = np.array(flagged, dtype=np.int32) - flagged[names.index("baseline")]
    stats = []
    for mask in (~ai, ai):
        counts = np.bincount(groups[mask], minlength=len(topics))
        change = np.stack(
            [np.bincount(groups[mask], weights=row[mask], minlength=len(topics)) for row in delta]
        )
        stats.append((counts, change))
    for i in range(N_BOOTSTRAP):
        draw = rng.integers(0, len(topics), size=len(topics))
        freq = np.bincount(draw, minlength=len(topics))
        for j, (counts, change) in enumerate(stats):
            deltas[i, j] = (change @ freq) / (counts @ freq)
    ci = np.quantile(deltas, [0.025, 0.975], axis=0)
    for k, name in enumerate(names):
        summary[name]["fpr_delta_ci95"] = ci[:, 0, k].tolist()
        summary[name]["recall_delta_ci95"] = ci[:, 1, k].tolist()
    return {
        "topics": len(topics),
        "human": int((~ai).sum()),
        "ai": int(ai.sum()),
        "models": summary,
    }


if __name__ == "__main__":
    export = {
        "bootstrap_replicates": N_BOOTSTRAP,
        "seed": 42,
        "cutoffs_sha256": sha256(FROZEN.read_bytes()).hexdigest(),
        "development": json.loads(FROZEN.read_bytes())["development"],
        **{panel: summarize(panel) for panel in PANELS},
    }
    (OUT / "summary.json").write_bytes(
        json.dumps(export, indent=2, allow_nan=False).encode() + b"\n"
    )

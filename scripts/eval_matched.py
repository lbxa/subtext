"""Freeze the comparisons on human controls, then open complete document panels."""

import argparse
import json
from dataclasses import asdict
from hashlib import sha256
from math import isclose, isfinite, log
from pathlib import Path

import polars as pl
from compare_followup import save
from matched import OUT, VALID
from score_matched import BASE, PATHS, freeze_info, panel
from sklearn.metrics import confusion_matrix, roc_auc_score
from subtext_eval.detection import ScoredDocument, evaluate
from subtext_eval.human_controls import upper_95
from subtext_eval.operating import Component, Detector, freeze, parse_detector
from subtext_eval.transfer import Prediction, transfer_report
from subtext_pipeline.llmtrace import read_english
from subtext_training.lexical import load_model
from summarize_followup import N_BOOTSTRAP, paired_intervals
from train_research import DATA

LOCK = OUT / "comparison.json"
FROZEN = "825b71755b24a761699d4039f87d768bdd9452ef0970c2e0fb45bc165590fe7a"
BOXER = Path("data/research/boxer")
RESERVE = "26894d242dc5aa117358d0c585a469dd42211cca46bbee2d53a075c45a9b9c27"
RECIPES = {
    "compact_blend": ("baseline", "matched"),
    "reference_baseline": ("logit", "baseline"),
    "reference_matched": ("logit", "matched"),
    "reference_both": ("logit", "baseline", "matched"),
}


def collect(split: str, frame: pl.DataFrame) -> dict[str, dict[str, float]]:
    data = {key: {} for key in frame["id"]}
    if not data or len(data) != len(frame):
        raise ValueError("Duplicate or missing document IDs")
    for name in ("baseline", "matched", "boxer"):
        if name == "boxer" and split == "paired":
            continue
        if split == "controls" and name in PATHS:
            model, _ = load_model(PATHS[name].read_bytes())
            for key, text in frame.select("id", "text").iter_rows():
                data[key][name] = model.score(text)
            continue
        root = BASE if name == "baseline" and split in ("historical", "confirmation") else OUT
        pending = set(data)
        with (root / f"{split}-{name}.jsonl").open("rb") as stream:
            for line in stream:
                row = json.loads(line)
                key, value = row["id"], row["score"]
                if key not in pending or type(value) is not float or not isfinite(value):
                    raise ValueError(f"Invalid {name} scores")
                pending.remove(key)
                data[key][name] = value
                if name == "boxer":
                    if not 0 <= value <= 1:
                        raise ValueError("Invalid neural probability")
                    p = max(1e-7, min(1 - 1e-7, value))
                    data[key]["logit"] = log(p / (1 - p))
        if pending:
            raise ValueError(f"Incomplete {name} scores")
    return data


def lock() -> None:
    info = freeze_info()
    frame = pl.read_parquet(OUT / "controls.parquet")
    if frame["ai"].any() or set(frame["pool"]) != {"gpt", "cal"}:
        raise ValueError("Expect only calibration controls")
    data = collect("controls", frame)
    limits = json.loads((BOXER / "v3_r1_ft_meta.json").read_bytes())["thresholds"]
    definitions = {
        "baseline": ("baseline", load_model(PATHS["baseline"].read_bytes())[1]),
        "matched": ("matched", info["cutoffs"]["0.005"]),
        "matched_strict": ("matched", info["cutoffs"]["0.001"]),
        "boxer": ("boxer", limits["fpr_0.001"]),
        "boxer_strict": ("boxer", limits["fpr_0.0001"]),
        "boxer_default": ("boxer", limits["thr_0.5"]),
    }
    detectors = {
        name: Detector((Component(key, 0.0, 1.0),), limit)
        for name, (key, limit) in definitions.items()
    }
    for name, keys in RECIPES.items():
        detectors[name] = freeze(data, keys, target_fpr=0.005)
    files = {**PATHS, "boxer": BOXER / "v3_r1_ft.safetensors"}
    save(
        LOCK,
        {
            "matched_training": info,
            "primary": "matched",
            "reference": "boxer",
            "controls": len(data),
            "control_ids": sha256("".join(data).encode()).hexdigest(),
            "detectors": {name: asdict(d) for name, d in detectors.items()},
            "model_bytes": {name: path.stat().st_size for name, path in files.items()},
            "sha256": {name: sha256(path.read_bytes()).hexdigest() for name, path in files.items()},
            "reserve": RESERVE,
        },
    )
    print("Lock", sha256(LOCK.read_bytes()).hexdigest(), len(data))


def report(split: str) -> dict:
    frozen = LOCK.read_bytes()
    if sha256(frozen).hexdigest() != FROZEN:
        raise ValueError(
            "Unexpected frozen configuration. Check the calibration inputs and device."
        )
    config = json.loads(frozen)
    frame = panel(split)
    if split == "final":
        retained = set(json.loads((OUT / "reserve.json").read_bytes())["documents"])
        expected = [
            (r.document_id, r.text, r.label, r.domain, r.topic_id)
            for r in read_english(DATA / "reserve/valid.jsonl", sha256=VALID)
            if r.document_id in retained and r.label != "mixed"
        ]
        if expected != frame.rows():
            raise ValueError("Incomplete or changed final panel")
    data = collect(split, frame)
    truth = (frame["label"] == "ai").to_numpy()
    summary = {}
    flagged = []
    for name, raw in config["detectors"].items():
        model = parse_detector(raw)
        if split == "paired" and any(c.name not in PATHS for c in model.components):
            continue
        rows = [
            Prediction(key, label, domain, topic, len(text.split()), model.score(data[key]))
            for key, text, label, domain, topic in frame.iter_rows()
        ]
        metrics = transfer_report(rows, expected_ids=frozenset(data), threshold=model.threshold)
        all_docs = metrics["binary"]
        decisions = [r.score >= model.threshold for r in rows]
        counts = confusion_matrix(truth, decisions, labels=[False, True]).ravel().tolist()
        area = roc_auc_score(truth, [r.score for r in rows])
        if counts != [
            all_docs["true_negative"],
            all_docs["false_positive"],
            all_docs["false_negative"],
            all_docs["true_positive"],
        ] or not isclose(area, all_docs["auroc"], rel_tol=0, abs_tol=1e-12):
            raise ValueError(f"Independent check failed for {split}/{name}")
        eligible = evaluate(
            (
                ScoredDocument(r.document_id, r.label == "ai", r.score)
                for r in rows
                if r.word_count >= 50
            ),
            threshold=model.threshold,
        )
        fp = all_docs["false_positive"]
        summary[name] = {
            **all_docs,
            "upper_95": upper_95(fp, fp + all_docs["true_negative"]),
            "eligible": eligible,
            "recall_with_minimum": eligible["true_positive"]
            / (all_docs["true_positive"] + all_docs["false_negative"]),
            "by_words": metrics["by_words"],
            "by_domain": metrics["by_domain"],
        }
        flagged.append(decisions)
        if split == "paired":
            unique = (
                frame.with_columns(pl.Series("flagged", flagged[-1]))
                .filter(pl.col("label") == "human")
                .unique(subset=["text"])
            )
            summary[name]["unique_human"] = {
                "documents": len(unique),
                "false_positive": int(unique["flagged"].sum()),
            }
            breakdown = {}
            for kind in ("fresh", "continuation"):
                items = [r for r in rows if r.domain.startswith(kind + "/")]
                breakdown[kind] = {
                    "ai": len(items),
                    "detected": sum(r.score >= model.threshold for r in items),
                }
            summary[name]["by_generation"] = breakdown
        print(
            split,
            name,
            fp,
            all_docs["true_positive"],
            round(all_docs["fpr"], 5),
            round(all_docs["recall"], 5),
        )
    if split in {"paired", "sample"}:
        # The human control sample and AI challenge have different sampling designs.
        return {
            "human": frame["label"].to_list().count("human"),
            "ai": frame["label"].to_list().count("ai"),
            "models": summary,
        }
    return paired_intervals(frame, summary, flagged)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "report"))
    if parser.parse_args().action == "freeze":
        lock()
        return
    freeze_info()
    if sha256((OUT / "reserve.json").read_bytes()).hexdigest() != RESERVE:
        raise ValueError("Final panel manifest changed")
    export = {
        "freeze": json.loads(LOCK.read_bytes()),
        "freeze_sha256": sha256(LOCK.read_bytes()).hexdigest(),
        "bootstrap_replicates": N_BOOTSTRAP,
        "seed": 42,
        **{split: report(split) for split in ("final", "historical", "confirmation", "paired")},
    }
    (OUT / "summary.json").write_bytes(
        json.dumps(export, indent=2, allow_nan=False).encode() + b"\n"
    )


if __name__ == "__main__":
    main()

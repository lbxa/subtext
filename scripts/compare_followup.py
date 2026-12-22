"""Freeze the development comparison before scoring the two external document panels."""

import argparse
import json
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import Literal

import polars as pl
from reserve_followup import HOLDOUT, OUT
from subtext_eval.detection import ScoredDocument, evaluate
from subtext_eval.operating import Component, Detector, by_length, freeze, parse_detector
from subtext_eval.transfer import Prediction, transfer_report
from subtext_pipeline.llmtrace import read_english
from subtext_training.lexical import load_model
from train_research import DATA, TEST_HASH

RESERVE_HASH = "c2ed1ec33f78d6ef4ad5e49fd7b150624b9f9dadec2a6714f96b5af8e3ea0c8d"
DEV_IDS = "871c63103fdf50b61334aac56a8c1a163599b70c3885f537a52dd0fa894ac5f1"
LEXICAL = {
    "baseline": Path("artifacts/lexical.model"),
    "balanced": OUT / "transfer-balanced/weights.model",
    "expanded": OUT / "transfer-balanced-mage/weights.model",
}
RECIPES = {
    "modernbert": ("modernbert",),
    "tmr": ("tmr",),
    "compact_pair": ("balanced", "expanded"),
    "encoder_pair": ("modernbert", "tmr"),
    "blend": ("expanded", "modernbert", "tmr"),
}
PANELS = ("confirmation", "historical")
FROZEN = OUT / "cutoffs.json"


def save(path: Path, result: object) -> None:
    raw = json.dumps(result, sort_keys=True, indent=2, allow_nan=False).encode()
    with path.open("xb") as stream:
        stream.write(raw)


def lexical_scores(panel: str, name: str) -> None:
    path = LEXICAL[name]
    model, _ = load_model(path.read_bytes())
    frame = pl.read_parquet(OUT / f"{panel}.parquet", columns=["id", "text"])
    output = OUT / f"{panel}-{name}.jsonl"
    scores = [{"id": key, "score": model.score(text)} for key, text in frame.iter_rows()]
    with output.open("xb") as stream:
        for score in scores:
            stream.write(json.dumps(score, allow_nan=False).encode() + b"\n")
    print(output, len(scores), flush=True)


def aligned(panel: str, identifiers: list[str]) -> dict[str, dict[str, float]]:
    result: dict[str, dict[str, float]] = {key: {} for key in identifiers}
    if not result or len(result) != len(identifiers):
        raise ValueError("Empty or duplicate panel")
    for name in (*LEXICAL, "modernbert", "tmr"):
        pending = set(result)
        with (OUT / f"{panel}-{name}.jsonl").open("rb") as stream:
            for line in stream:
                match json.loads(line):
                    case {"id": str() as key, "score": float() as score} if key in pending:
                        pending.remove(key)
                        result[key][name] = score
                    case _:
                        raise ValueError(f"Malformed or unexpected {name} prediction")
        if pending:
            raise ValueError(f"Incomplete {name} predictions")
    return result


def prepare_panels() -> None:
    if not FROZEN.exists():
        raise ValueError("Freeze development cutoffs before running the external panels")
    raw = (OUT / "reserve.json").read_bytes()
    if sha256(raw).hexdigest() != RESERVE_HASH:
        raise ValueError("Reserve manifest changed")
    retained = set(json.loads(raw)["documents"])
    for panel in PANELS:
        new = panel == "confirmation"
        rows = read_english(
            DATA / ("reserve/train.jsonl" if new else "test.jsonl"),
            sha256=HOLDOUT if new else TEST_HASH,
        )
        records = [
            (r.document_id, r.text, r.label, r.domain, r.topic_id)
            for r in rows
            if (not new or r.document_id in retained) and r.label != "mixed"
        ]
        frame = pl.DataFrame(
            records, schema=["id", "text", "label", "domain", "topic"], orient="row"
        )
        frame.write_parquet(OUT / f"{panel}.parquet")
        print(panel, len(frame))


def lock() -> None:
    frame = pl.read_parquet(OUT / "development.parquet")
    ids = frame["id"].to_list()
    if sha256("".join(ids).encode()).hexdigest() != DEV_IDS:
        raise ValueError("Development partition changed")
    data = aligned("development", ids)
    lengths = {k: len(t.split()) for k, t in frame.select("id", "text").iter_rows()}
    controls = {}
    dev = {}
    for key, pool, ai in frame.select("id", "pool", "ai").iter_rows():
        if pool in {"cal", "gpt"} and not ai:
            controls[key] = data[key]
        elif (pool == "dev_ai" and ai) or (pool == "dev_human" and not ai):
            dev[key] = ai
        else:
            raise ValueError("Contaminated controls or unrecognized label")
    detectors = {}
    for name, path in LEXICAL.items():
        _, threshold = load_model(path.read_bytes())
        detectors[name] = Detector((Component(name, 0.0, 1.0),), threshold)
    for name, names in RECIPES.items():
        detectors[name] = freeze(controls, names, target_fpr=0.005)
    # Pre-specify the accuracy cost of a more conservative tail. Keep the
    # original operating point in every table, including unsuccessful runs.
    for name in ("expanded", "blend"):
        detectors[name + "_strict"] = freeze(controls, RECIPES.get(name, (name,)), target_fpr=0.001)
    for name in ("baseline", "expanded", "compact_pair", "blend"):
        detectors[name + "_length"] = by_length(
            detectors[name], controls, lengths, target_fpr=0.005
        )
    metrics = {}
    for name, model in detectors.items():
        scores = [ScoredDocument(k, ai, model.score(data[k], lengths[k])) for k, ai in dev.items()]
        metrics[name] = evaluate(scores, threshold=model.threshold)
        print(name, metrics[name]["fpr"], metrics[name]["recall"], metrics[name]["auroc"])
    result = {
        "primary": "expanded",
        "strict_target": 0.001,
        "target": 0.005,
        "calibration": len(controls),
        "reserve": RESERVE_HASH,
        "development": metrics,
        "models": {k: sha256(p.read_bytes()).hexdigest() for k, p in LEXICAL.items()},
        "detectors": {k: asdict(v) for k, v in detectors.items()},
    }
    save(FROZEN, result)


def report(panel: Literal["confirmation", "historical"]) -> None:
    frozen = FROZEN.read_bytes()
    info = json.loads(frozen)
    for name, path in LEXICAL.items():
        if info["models"][name] != sha256(path.read_bytes()).hexdigest():
            raise ValueError("Frozen weights changed")
    frame = pl.read_parquet(OUT / f"{panel}.parquet")
    data = aligned(panel, frame["id"].to_list())
    results = {}
    for name, raw in info["detectors"].items():
        model = parse_detector(raw)
        rows = [
            Prediction(key, label, domain, topic, n, model.score(data[key], n))
            for key, text, label, domain, topic in frame.iter_rows()
            for n in (len(text.split()),)
        ]
        metrics = transfer_report(rows, expected_ids=frozenset(data), threshold=model.threshold)
        eligible = [r for r in rows if r.word_count >= 50]
        metrics["at_least_50_words"] = evaluate(
            (ScoredDocument(r.document_id, r.label == "ai", r.score) for r in eligible),
            threshold=model.threshold,
        )
        results[name] = metrics
        print(panel, name, metrics["binary"])
    save(
        OUT / f"{panel}-report.json",
        {"freeze_sha256": sha256(frozen).hexdigest(), "results": results},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("lexical", "freeze", "panels", "report"))
    parser.add_argument("--panel", choices=("development", *PANELS), default="development")
    parser.add_argument("--model", choices=LEXICAL)
    args = parser.parse_args()
    if args.action == "lexical":
        for name in [args.model] if args.model else LEXICAL:
            lexical_scores(args.panel, name)
    elif args.action == "panels":
        prepare_panels()
    elif args.action == "freeze":
        lock()
    elif args.panel in PANELS:
        report(args.panel)
    else:
        parser.error("Report needs an external panel")


if __name__ == "__main__":
    main()

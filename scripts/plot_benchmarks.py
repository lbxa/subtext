"""Rebuild the website's aggregate figures from the frozen English LLMTrace run."""

import json
from dataclasses import dataclass
from hashlib import file_digest
from math import isclose
from pathlib import Path
from typing import Literal

import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter
from score_research import DATA_HASH, align
from sklearn.metrics import auc, roc_curve
from subtext_eval.transfer import transfer_report
from subtext_pipeline.llmtrace import TraceDocument, read_english

OUT = Path("apps/website/figures")
BLUE, ORANGE = "#235de1", "#c45b19"
INK, MUTED = "#191d26", "#545e6e"


@dataclass(frozen=True, slots=True)
class Curve:
    x: tuple[float, ...]
    y: tuple[float, ...]
    fpr: float
    recall: float


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def measure(
    name: Literal["lexical", "reference"],
    documents: tuple[TraceDocument, ...],
    threshold: float,
    model: Path,
) -> tuple[Curve, dict[str, object]]:
    scores = Path(f"runs/{name}.jsonl")
    rows = align(scores, documents)
    report = transfer_report(
        rows, expected_ids=frozenset(doc.document_id for doc in documents), threshold=threshold
    )
    expected = {
        **report,
        "model": name,
        "model_sha256": digest(model),
        "scores_sha256": digest(scores),
        "test_sha256": DATA_HASH,
    }
    if expected != json.loads(Path(f"runs/{name}-report.json").read_bytes()):
        raise ValueError(f"{name} scores, model or metrics differ from the saved run")

    binary = [row for row in rows if row.label != "mixed"]
    x, y, _ = roc_curve([row.label == "ai" for row in binary], [row.score for row in binary])
    match report["binary"]:
        case {"fpr": float() as fpr, "recall": float() as recall, "auroc": float() as area} if (
            isclose(auc(x, y), area, abs_tol=1e-12)
        ):
            curve = Curve(tuple(x), tuple(y), fpr, recall)
        case _:
            raise ValueError(f"Inconsistent {name} ROC curve")
    return curve, {**report, "model_bytes": model.stat().st_size}


def save(fig: Figure, stem: str, *, narrow_height: float) -> None:
    try:
        fig.savefig(OUT / f"{stem}.svg", dpi=150, metadata={"Date": None})
        # Reflow the axes at phone width instead of scaling down the labels.
        fig.set_size_inches(3.6, narrow_height)
        fig.savefig(OUT / f"{stem}-small.svg", dpi=150, metadata={"Date": None})
    finally:
        plt.close(fig)


def plot_roc(subtext: Curve, reference: Curve, *, zoom: bool) -> None:
    fig, ax = plt.subplots(figsize=(5.7, 3.55), layout="constrained")
    right = 0.05 if zoom else 1
    ax.set(xlim=(0, right), ylim=(0, 1.015), xlabel="False positive rate", ylabel="AI recall")
    ax.set_xticks([i * right / 5 for i in range(6)])
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(color="#e6e9ef", linewidth=0.75)
    if zoom:
        ax.axvline(0.01, color=MUTED, linestyle=(0, (3, 3)), lw=1)
        ax.annotate("1% limit", (0.01, 0.92), (6, 0), textcoords="offset points", color=MUTED)
    else:
        ax.plot([0, 1], [0, 1], color="#a9b0bc", lw=1, linestyle=(0, (4, 4)))
    handles = []
    for curve, label, color, marker in (
        (subtext, "Subtext", BLUE, "o"),
        (reference, "GPTTrace", ORANGE, "s"),
    ):
        ax.plot(curve.x, curve.y, color=color, lw=1.9)
        if curve.fpr <= right:
            ax.plot(
                curve.fpr,
                curve.recall,
                marker=marker,
                color=color,
                ms=8,
                mec="white",
                mew=1.4,
                clip_on=False,
            )
        handles.append(Line2D([], [], color=color, marker=marker, ms=5, lw=2, label=label))
    ax.legend(handles=handles, loc="lower right", frameon=False, handlelength=1.6)
    save(fig, "roc-zoom" if zoom else "roc", narrow_height=2.9)


def error_rates(groups: object, *, human: bool) -> tuple[tuple[str, float], ...]:
    if not isinstance(groups, dict):
        raise TypeError("Missing breakdown")
    result = []
    for key, values in groups.items():
        field = "fpr" if human else "fnr"
        if not isinstance(key, str) or not isinstance(values, dict):
            raise TypeError("Invalid group")
        rate = values.get(field)
        if not isinstance(rate, float) or not 0 <= rate <= 1:
            raise ValueError(f"Missing {field} for {key}")
        label = key.replace("_", " ").capitalize()
        result.append((label, rate))
    return tuple(result)


def plot_errors(rows: tuple[tuple[str, float], ...], stem: str, *, human: bool) -> None:
    labels, rates = zip(*rows, strict=True)
    right = 0.06 if human else 0.70
    if max(rates) > right:
        raise ValueError(f"Review the {stem} axis range")
    height = 0.32 * len(rows) + 0.4
    fig, ax = plt.subplots(figsize=(5, height), layout="constrained")
    positions = range(len(rows))
    ax.set_xlim(0, right)
    ax.set_yticks(positions, labels)
    ax.invert_yaxis()
    ax.set_xticks([i / (100 if human else 10) for i in range(0, 7, 2)])
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="x", color="#e6e9ef", linewidth=0.75)
    ax.tick_params(axis="y", labelcolor=INK)
    ax.barh(positions, rates, height=0.48, color=BLUE)
    for i, rate in enumerate(rates):
        ax.text(1.03, i, f"{rate:.2%}", transform=ax.get_yaxis_transform(), va="center", color=INK)
    save(fig, stem, narrow_height=height)


def chrome_results(path: Path) -> dict[str, float | int]:
    match json.loads(path.read_bytes()):
        case {
            "ok": True,
            "cpu": "Apple M4 Max",
            "synthetic_words": 1000,
            "trials": 50,
            "p50_ms": float() as median,
            "p95_ms": float() as p95,
            "worker_js_heap_bytes": list() as heap,
        } if 0 < median <= p95 and heap and all(type(n) is int and n > 0 for n in heap):
            return {
                "p50_ms": round(median, 2),
                "p95_ms": round(p95, 2),
                "heap_min_bytes": min(heap),
                "heap_max_bytes": max(heap),
            }
        case _:
            raise ValueError("Unexpected Chrome resource run")


def plot_validation() -> None:
    """Draw the last LLMTrace comparison from the same aggregate used by React."""
    data = json.loads((OUT / "recall.json").read_bytes())
    models = data["final"]["models"]
    labels = {
        "baseline": "Original",
        "matched": "Matched",
        "compact_blend": "Both compact",
        "boxer": "Wizard Boxer",
        "reference_baseline": "Boxer + original",
        "reference_matched": "Boxer + matched",
        "reference_both": "All three",
    }
    for panel in ("all", "eligible"):
        selection = [models[key] for key in labels]
        if panel == "eligible":
            selection = [row["eligible"] for row in selection]
        for metric in ("fpr", "recall"):
            human = metric == "fpr"
            counts = [
                (row["false_positive"], row["true_negative"])
                if human
                else (row["true_positive"], row["false_negative"])
                for row in selection
            ]
            totals = {a + b for a, b in counts}
            if len(totals) != 1 or (
                panel == "all" and totals != {data["final"]["human" if human else "ai"]}
            ):
                raise ValueError("The models scored different validation documents")
            rates = [a / (a + b) for a, b in counts]
            if rates != [row[metric] for row in selection]:
                raise ValueError("Counts do not match the reported rates")
            # Keep the same visual scale when switching the document length filter.
            right, step = (5, 1) if human else (100, 25)
            if max(rates) > right / 100:
                raise ValueError(f"Review the validation {metric} scale for both length filters")
            fig, ax = plt.subplots(figsize=(5, 2.96), layout="constrained")
            positions = range(len(labels))
            ax.set_yticks(positions, list(labels.values()))
            ax.invert_yaxis()
            ax.set_xlim(0, right / 100)
            ax.set_xticks([i / 100 for i in range(0, right + 1, step)])
            ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            ax.grid(axis="x", color="#e6e9ef", linewidth=0.75)
            ax.tick_params(axis="y", labelcolor=INK)
            ax.barh(positions, rates, height=0.5, color=[BLUE] * 3 + [ORANGE] * 4)
            if human:
                ax.axvline(0.01, color=INK, linestyle=(0, (3, 3)), lw=1)
            for i, rate in enumerate(rates):
                ax.text(1.03, i, f"{rate:.2%}", transform=ax.get_yaxis_transform(), va="center")
            save(fig, f"validation-{panel}-{metric}", narrow_height=2.96)


def main() -> None:
    docs = read_english(Path("data/research/test.jsonl"), sha256=DATA_HASH)
    match json.loads(Path("artifacts/freeze.json").read_bytes()):
        case {"threshold": float() as threshold, "reference_threshold": 0.0}:
            subtext, local = measure("lexical", docs, threshold, Path("artifacts/lexical.model"))
            reference, external = measure(
                "reference", docs, 0.0, Path("data/research/model_quantized.onnx")
            )
        case _:
            raise ValueError("Missing frozen cutoffs")
    summary = {
        "subtext": local,
        "gpttrace": external,
        "chrome": chrome_results(Path("runs/resources.json")),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    with plt.rc_context(
        {
            "svg.hashsalt": "subtext",
            "svg.fonttype": "none",
            "path.simplify": False,
            "font.size": 10.5,
            "font.sans-serif": ["DejaVu Sans", "Arial"],
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.axisbelow": True,
            "axes.labelpad": 8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "xtick.major.pad": 6,
            "ytick.major.pad": 7,
        }
    ):
        plot_validation()
        for zoom in (False, True):
            plot_roc(subtext, reference, zoom=zoom)
        for key in ("domain", "words"):
            for side in ("human", "ai"):
                rows = error_rates(local[f"by_{key}"], human=side == "human")
                if key == "words":
                    rows = tuple(reversed(rows))
                plot_errors(rows, f"{key}-{side}", human=side == "human")
    (OUT / "metrics.json").write_bytes(
        json.dumps(summary, indent=2, allow_nan=False).encode() + b"\n"
    )
    matched = chrome_results(Path("docs/results/matched-resources.json"))
    (OUT / "matched-chrome.json").write_bytes(
        json.dumps(matched, indent=2, allow_nan=False).encode() + b"\n"
    )


if __name__ == "__main__":
    main()

"""Predict GPTTrace document logits on the pinned English LLMTrace split, offline."""

import argparse
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

import numpy as np
import tokenizers
from subtext_pipeline.llmtrace import read_english

DATA = Path("data/research")
MODEL = "7614677d23d9f15595fe0b1a0a824260039a78bf05a62400fdde1724150f5ec9"
TOKENIZER = "ca870c678352403d107496dc78899fa666ed0f56fef63e88ae398fafe5d78c45"
TEST = "0b879a39d7a1c1147636f87e8f6a626a46c8e5cdf83a85d0c00a636c1c08e97e"
REVISION = "9dadc95474b74a7be285866203788a6568b3c216"
WORKERS = 8

# Match the lookalike mappings in nakas/gpttrace-ettin150-text-v5e at REVISION.
_TO_LATIN = str.maketrans(
    "аеорсухіјѕһԁԛԝӏАВЕКМНОРСТХІЈЅҮԀԚԜΑΒΕΖΗΙΚΜΝΟΡΤΥΧονικρτυχα",
    "aeopcyxijshdqwlABEKMHOPCTXIJSYDQWABEZHIKMNOPTYXovikptuxa",
)
_GREEK_CYRILLIC = re.compile(r"[\u0370-\u052f]")


def normalize(text: str) -> str:
    """Remove hidden formatting, preserving words that still contain Greek or Cyrillic."""
    clean = "".join(
        c for c in text if unicodedata.category(c) != "Cf" and not "\ufe00" <= c <= "\ufe0f"
    )
    latin = clean.translate(_TO_LATIN)
    if clean == latin or len(re.findall("[A-Za-z]", clean)) <= len(_GREEK_CYRILLIC.findall(latin)):
        return clean

    def restore_word(match: re.Match[str]) -> str:
        word = match.group()
        return clean[match.start() : match.end()] if _GREEK_CYRILLIC.search(word) else word

    return re.sub(r"[^\W\d_]+", restore_word, latin)


def _verified(name: str, digest: str) -> bytes:
    raw = (DATA / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{name} SHA-256 mismatch")
    return raw


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve() == args.summary.resolve():
        parser.error("Use distinct prediction and summary paths")
    for path in (args.output, args.summary):
        if path.exists() or not path.parent.is_dir():
            parser.error(f"Choose an unused path in an existing directory: {path}")

    start = perf_counter()
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"  # Must precede the first runtime import.
    import onnxruntime as ort

    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        _verified("model_quantized.onnx", MODEL), options, providers=["CPUExecutionProvider"]
    )
    tokenizer = tokenizers.Tokenizer.from_str(
        _verified("tokenizer.json", TOKENIZER).decode("utf-8")
    ).compile()

    def predict(text: str) -> tuple[float, bool]:
        ids = tokenizer.encode(normalize(text), truncation=None).ids
        truncated = len(ids) > 512
        if truncated:
            ids = ids[:511] + ids[-1:]  # Retain the closing separator.
        tokens = np.array([ids], dtype=np.int64)
        inputs = {"input_ids": tokens, "attention_mask": np.ones_like(tokens)}
        logits = session.run(["logits"], inputs)[0]
        if not isinstance(logits, np.ndarray) or logits.shape != (1, 2):
            raise ValueError("Expected one pair of human and AI logits")
        score = float(logits[0, 1] - logits[0, 0])
        if not math.isfinite(score):
            raise ValueError("Non-finite model score")
        return score, truncated

    documents = read_english(DATA / "test.jsonl", sha256=TEST)
    ready = perf_counter()
    truncated = 0
    predictions = bytearray()
    # Dynamic INT8 activation ranges depend on the batch. Isolate each input.
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = pool.map(predict, (d.text for d in documents), buffersize=4 * WORKERS)
        for i, (doc, (score, cut)) in enumerate(zip(documents, results, strict=True), 1):
            truncated += cut
            record = {"document_id": doc.document_id, "score": score}
            predictions.extend((json.dumps(record, separators=(",", ":")) + "\n").encode())
            if i % 250 == 0:
                print(f"{i}/{len(documents)} predictions", file=sys.stderr, flush=True)

    end = perf_counter()
    report = {
        "model": "nakas/gpttrace-ettin150-text-v5e",
        "revision": REVISION,
        "model_sha256": MODEL,
        "tokenizer_sha256": TOKENIZER,
        "test_sha256": TEST,
        "predictions_sha256": hashlib.sha256(predictions).hexdigest(),
        "documents": len(documents),
        "truncated": truncated,
        "max_tokens": 512,
        "score": "ai_logit_minus_human_logit",
        "providers": session.get_providers(),
        "batch_size": 1,
        "workers": WORKERS,
        "threads_per_call": 1,
        "onnxruntime": ort.__version__,
        "tokenizers": tokenizers.__version__,
        "numpy": np.__version__,
        "python": sys.version.split()[0],
        "setup_seconds": ready - start,
        "prediction_seconds": end - ready,
    }
    with args.output.open("xb") as output:
        output.write(predictions)
    with args.summary.open("x", encoding="utf-8") as summary:
        json.dump(report, summary, indent=2, sort_keys=True, allow_nan=False)
        summary.write("\n")


if __name__ == "__main__":
    main()

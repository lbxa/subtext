# /// script
# requires-python = "==3.14.*"
# dependencies = [
#   "numpy==2.5.5",
#   "polars==2.2.0",
#   "safetensors==0.8.0",
#   "torch==2.16.0",
#   "transformers==5.27.1",
#   "tokenizers==0.23.3",
# ]
# ///
"""Score the two pinned safetensors classifiers offline in an isolated environment."""

import argparse
import json
import math
import re
import unicodedata
from hashlib import file_digest
from pathlib import Path
from time import monotonic

import polars as pl
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = Path("runs/followup")
WEIGHTS = {
    "modernbert": "ccc7bc942ebfe8cc21a35d64b2124a7cff0702a0a9e71b1f9b8e0eba53b0ddd5",
    "tmr": "a74ea30f5db6a1094510be903ce374426191addaf7d860b766077de246d32358",
}
TOKENIZERS = {
    "modernbert": "6c8aaa9a542084f2457eab775d4eeb51f92a70c0fd9de28d5edb0ddec3c08d30",
    "tmr": "1f33749d010b4d63908e5c174c341622cb45039dd73a139dcd95bd74cc7e304b",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\u200b-\u200f\u2060\ufeff\u00ad]", "", text)
    return " ".join(text.split())


@torch.inference_mode()
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=WEIGHTS)
    parser.add_argument("split", choices=("development", "confirmation", "historical"))
    args = parser.parse_args()
    path = Path("data/research") / args.name
    for file, hashes in (("model.safetensors", WEIGHTS), ("tokenizer.json", TOKENIZERS)):
        with (path / file).open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != hashes[args.name]:
                raise ValueError(f"Unexpected {file}")
    data = pl.read_parquet(ROOT / f"{args.split}.parquet", columns=["id", "text"])
    if data["id"].n_unique() != len(data):
        raise ValueError("Duplicate input IDs")
    dest = ROOT / f"{args.split}-{args.name}.jsonl"
    if dest.exists():
        raise FileExistsError(dest)
    start = monotonic()
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    dtype = torch.float16 if device == "mps" else torch.float32
    print(args, device, dtype, len(data), flush=True)
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False)
    model = (
        AutoModelForSequenceClassification.from_pretrained(
            path,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            dtype=dtype,
            attn_implementation="sdpa",
        )
        .eval()
        .to(device)
    )
    ids = data["id"].to_list()
    inputs = [normalize(t) if args.name == "modernbert" else t for t in data["text"]]
    tokens = tokenizer(
        inputs, truncation=True, max_length=512, padding=False, return_attention_mask=False
    )["input_ids"]
    order = sorted(range(len(tokens)), key=lambda i: len(tokens[i]))
    print("Encoded", round(monotonic() - start, 1), flush=True)
    size = 32
    records = []
    for offset in range(0, len(order), size):
        batch = order[offset : offset + size]
        width = math.ceil(max(len(tokens[i]) for i in batch) / 32) * 32
        x = torch.tensor(
            [tokens[i] + [tokenizer.pad_token_id] * (width - len(tokens[i])) for i in batch],
            dtype=torch.long,
        )
        mask = torch.arange(width)[None, :] < torch.tensor([len(tokens[i]) for i in batch])[:, None]
        logits = (
            model(input_ids=x.to(device), attention_mask=mask.long().to(device))
            .logits.float()
            .cpu()
        )
        if logits.shape != (len(batch), 2) or not torch.isfinite(logits).all():
            raise ValueError("Bad logits")
        for i, score in zip(batch, (logits[:, 1] - logits[:, 0]).tolist(), strict=True):
            records.append({"id": ids[i], "score": score})
        if offset % 1024 == 0:
            print(offset + len(batch), width, round(monotonic() - start, 1), flush=True)
    with dest.open("xb") as stream:
        for record in records:
            stream.write(json.dumps(record, allow_nan=False).encode() + b"\n")
    print(dest, len(records), round(monotonic() - start, 1), flush=True)


if __name__ == "__main__":
    main()

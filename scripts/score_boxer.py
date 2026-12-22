"""Local Wizard Boxer v0.3.1 reference. Use the isolated score_encoder environment."""

import argparse
import json
from collections import defaultdict
from hashlib import file_digest
from pathlib import Path
from time import monotonic

import polars as pl
import torch
from boxer_text import k2, windows
from safetensors.torch import load_file
from transformers import AutoConfig, AutoModel, AutoTokenizer

ROOT = Path("data/research/boxer")
OUT = Path("runs/matched")
HASHES = {
    "v3_r1_ft.safetensors": "d742099349c81376f05446a8c0166256f52ec8e96ebdc3188cb351959a38d17c",
    "v3_r1_ft_meta.json": "c89bc2adbd2d1e010b379182e3d33b709882b49d337b109411e68d2a19b69e75",
    "config.json": "1609d59e627c33eaed524b4f01e546d42e84190a079a5a5ded84b212c41c324f",
    "tokenizer.json": "9fd55248d51d33976b324fc11592e28071da7d41e0e9401dfb7082e30574b7b1",
    "tokenizer_config.json": "3cd2017ff46d0a527e5d39cae39272eccfa1f19bb9f89b05d166aab2e38354e2",
    "special_tokens_map.json": "ea97ecdbcc73713039d8d64dbb05e3689495c96657fbd9a18f5bed381be81049",
}


class Reference(torch.nn.Module):
    def __init__(self) -> None:
        super().__init__()
        config = AutoConfig.from_pretrained(ROOT, local_files_only=True, trust_remote_code=False)
        self.encoder = AutoModel.from_config(config, attn_implementation="sdpa")
        self.head = torch.nn.Linear(config.hidden_size, 1)

    def forward(self, ids: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        features = self.encoder(input_ids=ids, attention_mask=mask).last_hidden_state
        weights = mask.unsqueeze(-1).to(features.dtype)
        pooled = (features * weights).sum(dim=1) / weights.sum(dim=1).clamp_min(1)
        return self.head(pooled).flatten()


@torch.inference_mode()
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "panel", choices=("final", "historical", "confirmation", "controls", "sample")
    )
    args = parser.parse_args()
    dest = OUT / f"{args.panel}-boxer.jsonl"
    if dest.exists():
        raise FileExistsError(dest)
    for name, digest in HASHES.items():
        with (ROOT / name).open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected {name}")
    path = OUT if args.panel in {"final", "controls", "sample"} else Path("runs/followup")
    frame = pl.read_parquet(path / f"{args.panel}.parquet", columns=["id", "text"])
    start = monotonic()
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(args.panel, device, len(frame))
    tokenizer = AutoTokenizer.from_pretrained(ROOT, local_files_only=True, trust_remote_code=False)
    model = Reference()
    model.load_state_dict(load_file(ROOT / "v3_r1_ft.safetensors"), strict=True)
    model.to(device).eval()
    rows = [(key, window) for key, text in frame.iter_rows() for window in windows(text)]
    tokens = tokenizer(
        [window for _, window in rows],
        truncation=True,
        max_length=512,
        padding=False,
        return_attention_mask=False,
    )["input_ids"]
    order = sorted(range(len(rows)), key=lambda i: len(tokens[i]))
    scores = defaultdict(list)
    for offset in range(0, len(order), 32):
        group = order[offset : offset + 32]
        inputs = tokenizer.pad(
            {"input_ids": [tokens[i] for i in group]},
            padding=True,
            pad_to_multiple_of=32,
            return_tensors="pt",
        )
        with torch.autocast(device_type=device, dtype=torch.bfloat16, enabled=device == "mps"):
            logits = model(inputs.input_ids.to(device), inputs.attention_mask.to(device))
        if not torch.isfinite(logits).all():
            raise ValueError("Nonfinite logits")
        for i, p in zip(group, logits.float().sigmoid().cpu().tolist(), strict=True):
            scores[rows[i][0]].append(p)
        if offset % 1024 == 0:
            print(offset, len(rows), round(monotonic() - start, 1), flush=True)
    if len(scores) != len(frame):
        raise ValueError("Missing scores or duplicate documents")
    with dest.open("xb") as f:
        for key, values in scores.items():
            score = k2(values)
            f.write(
                json.dumps({"id": key, "score": score, "windows": len(values)}).encode() + b"\n"
            )
    print(dest, len(scores), round(monotonic() - start, 1))


if __name__ == "__main__":
    main()

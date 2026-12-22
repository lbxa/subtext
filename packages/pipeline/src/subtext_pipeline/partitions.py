from collections.abc import Sequence
from pathlib import Path

import polars as pl
from subtext_contracts.annotations import SPLITS


def audit_partitions(shards: Sequence[Path]) -> pl.DataFrame:
    """Count documents and source groups per split, rejecting leaks across Parquet shards."""
    if not shards:
        raise ValueError("No Parquet shards supplied")
    counts = (
        pl.scan_parquet(shards).group_by("source_group_id", "split").len(name="documents").collect()
    )
    if counts.is_empty():
        raise ValueError("No documents in Parquet shards")
    groups = counts["source_group_id"]
    if groups.dtype != pl.String or groups.fill_null("").str.strip_chars().eq("").any():
        raise ValueError("Expected a nonempty source_group_id on every document")
    splits = counts["split"]
    if splits.dtype != pl.String or not splits.is_in(SPLITS).fill_null(False).all():
        raise ValueError(f"Expected split in {SPLITS}")
    leaked = groups.filter(groups.is_duplicated())
    if len(leaked):
        raise ValueError(f"Source group {leaked.min()!r} appears in multiple splits")

    return (
        counts.group_by("split")
        .agg(pl.len().alias("source_groups"), pl.col("documents").sum())
        .sort("split")
    )

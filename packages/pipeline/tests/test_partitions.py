import polars as pl
import pytest
from subtext_pipeline.partitions import audit_partitions


def test_partition_summary_is_independent_of_shard_order(tmp_path):
    first = tmp_path / "1.parquet"
    second = tmp_path / "2.parquet"
    pl.DataFrame({"source_group_id": ["a", "b"], "split": ["train", "test"]}).write_parquet(first)
    pl.DataFrame({"source_group_id": ["c", "a"], "split": ["train", "train"]}).write_parquet(second)
    expected = [
        {"split": "test", "source_groups": 1, "documents": 1},
        {"split": "train", "source_groups": 2, "documents": 3},
    ]
    assert audit_partitions([first, second]).to_dicts() == expected
    assert audit_partitions([second, first]).to_dicts() == expected


def test_leak_across_shards(tmp_path):
    shards = [tmp_path / "a.parquet", tmp_path / "b.parquet"]
    for path, split in zip(shards, ("calibration", "development"), strict=True):
        pl.DataFrame({"source_group_id": ["shared"], "split": [split]}).write_parquet(path)
    with pytest.raises(ValueError, match="'shared' appears in multiple splits"):
        audit_partitions(shards)


@pytest.mark.parametrize(
    ("group", "split"), [("a", None), ("a", "typo"), (None, "train"), (" ", "test")]
)
def test_missing_group_or_bad_split(tmp_path, group, split):
    path = tmp_path / "shard.parquet"
    pl.DataFrame({"source_group_id": ["b", group], "split": ["train", split]}).write_parquet(path)
    with pytest.raises(ValueError, match="source_group_id|split"):
        audit_partitions([path])


def test_empty_input(tmp_path):
    with pytest.raises(ValueError, match="No Parquet shards"):
        audit_partitions([])
    path = tmp_path / "empty.parquet"
    pl.DataFrame(schema={"source_group_id": pl.String, "split": pl.String}).write_parquet(path)
    with pytest.raises(ValueError, match="No documents"):
        audit_partitions([path])

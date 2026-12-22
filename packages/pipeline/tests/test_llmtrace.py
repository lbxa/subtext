import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest
from subtext_pipeline.llmtrace import TraceDocument, read_english


def _row(**changes: object) -> bytes:
    values = {
        "lang": "eng",
        "topic_id": "topic-a",
        "label": "human",
        "data_type": "review",
        "text": "  Synthetic e\u0301😀\r\nSecond line.  ",
        "model": "",
        "prompt": None,
        "ai_char_intervals": [],
    }
    return json.dumps(values | changes, ensure_ascii=False).encode("utf-8")


def _read(directory: Path, payload: bytes) -> tuple[TraceDocument, ...]:
    path = directory / "split.jsonl"
    path.write_bytes(payload)
    return read_english(path, sha256=hashlib.sha256(payload).hexdigest())


def test_document_labels_and_original_line_numbers(tmp_path: Path) -> None:
    rows = (
        _row(),
        _row(lang="ru", topic_id="skip"),
        _row(label="mixed", model="editor", text="Edited."),
        _row(label="ai", model=None, text="Generated.", data_type="paper_abstract"),
    )
    raw = b"\r\n".join(rows) + b"\r\n"
    digest = hashlib.sha256(raw).hexdigest()
    docs = _read(tmp_path, raw)
    assert len(rows) - len(docs) == 1
    assert [doc.document_id for doc in docs] == [f"llmtrace:{digest}:{n}" for n in (1, 3, 4)]
    assert [doc.label for doc in docs] == ["human", "mixed", "ai"]
    assert [doc.model for doc in docs] == [None, "editor", None]
    assert {doc.topic_id for doc in docs} == {"topic-a"}
    assert docs[2].domain == "paper_abstract"
    assert docs[0].text == "  Synthetic e\u0301😀\r\nSecond line.  "
    assert "Synthetic" not in repr(docs)
    assert _read(tmp_path, raw) == docs
    assert replace(docs[0], domain="news").domain == "news"
    assert docs[0].domain == "review"


def test_verify_snapshot_before_parsing(tmp_path: Path) -> None:
    path = tmp_path / "split.jsonl"
    raw = _row()
    path.write_bytes(raw + b"\n{")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        read_english(path, sha256=hashlib.sha256(raw).hexdigest())


def test_optional_model_and_unconsumed_metadata(tmp_path: Path) -> None:
    row = json.loads(_row())
    del row["model"]
    del row["ai_char_intervals"]
    rows = (json.dumps(row).encode(), _row(model="human"), _row(label="ai", model="unknown"))
    assert [doc.model for doc in _read(tmp_path, b"\n".join(rows))] == [None, "human", "unknown"]


@pytest.mark.parametrize(
    ("invalid", "reason"),
    [
        (b"{", "invalid UTF-8 JSON"),
        (b"\xff", "invalid UTF-8 JSON"),
        (b"null", "JSON object"),
        (b'{"text":"secret","text":"secret"}', "duplicate JSON field"),
        (_row(prompt=float("nan")), "non-finite JSON"),
        (_row(lang="fr"), "language"),
        (_row(label="unknown"), "label"),
        (_row(data_type=" "), "data_type"),
        (_row(topic_id=123), "topic_id"),
        (_row(text="  "), "text"),
        (_row(lang="ru", text=None), "text"),
        (_row(model=False), "model"),
    ],
)
def test_reject_bad_row_without_echoing_text(tmp_path: Path, invalid: bytes, reason: str) -> None:
    with pytest.raises(ValueError, match=f"line 2: .*{reason}") as error:
        _read(tmp_path, b"\n".join((_row(), invalid, _row())))
    assert "secret" not in str(error.value)
    assert "Synthetic" not in str(error.value)


@pytest.mark.parametrize("raw", [b"", _row(lang="ru")])
def test_no_english_examples(tmp_path: Path, raw: bytes) -> None:
    with pytest.raises(ValueError, match="no English documents"):
        _read(tmp_path, raw)

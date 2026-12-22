"""Read a pinned LLMTrace Detection JSONL split for document evaluation only.

Keep mixed documents distinct. This adapter neither interprets character intervals
nor produces localization scores or training records.
"""

import hashlib
import json
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Literal, Never

type TraceLabel = Literal["human", "ai", "mixed"]


@dataclass(frozen=True, slots=True)
class TraceDocument:
    document_id: str
    topic_id: str
    text: str = field(repr=False)
    label: TraceLabel
    domain: str
    model: str | None


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON field")
    return fields


def _reject_constant(_: str) -> Never:
    raise ValueError("non-finite JSON number")


def _required(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing or invalid {name}")
    value.encode("utf-8")  # Reject unpaired surrogates introduced by JSON escapes.
    return value


def _label(value: object) -> TraceLabel:
    match value:
        case "human" | "ai" | "mixed" as label:
            return label
        case _:
            raise ValueError("unexpected label")


def _parse(line: bytes, document_id: str) -> TraceDocument | None:
    row: object = json.loads(
        line.decode("utf-8"), object_pairs_hook=_unique_fields, parse_constant=_reject_constant
    )
    if not isinstance(row, dict):
        raise TypeError("expected a JSON object")
    language = row.get("lang")
    if language not in ("eng", "ru"):
        raise ValueError("unexpected language")
    label = _label(row.get("label"))
    topic_id = _required(row.get("topic_id"), "topic_id")
    text = _required(row.get("text"), "text")
    domain = _required(row.get("data_type"), "data_type")
    model: object = row.get("model")
    if model is not None:
        if not isinstance(model, str):
            raise TypeError("invalid model")
        model = _required(model, "model") if model.strip() else None
    if language == "ru":
        return None
    return TraceDocument(document_id, topic_id, text, label, domain, model)


def read_english(path: Path, *, sha256: str) -> tuple[TraceDocument, ...]:
    """Verify the same bytes we parse. The line number counts all rows, including Russian."""
    snapshot = path.read_bytes()
    if hashlib.sha256(snapshot).hexdigest() != sha256:
        raise ValueError("LLMTrace SHA-256 mismatch")
    documents: list[TraceDocument] = []
    for number, line in enumerate(BytesIO(snapshot), start=1):
        try:
            document = _parse(line, f"llmtrace:{sha256}:{number}")
        except json.JSONDecodeError, UnicodeError, RecursionError:
            raise ValueError(f"LLMTrace line {number}: invalid UTF-8 JSON") from None
        except (TypeError, ValueError) as error:
            raise ValueError(f"LLMTrace line {number}: {error}") from None
        if document is not None:
            documents.append(document)
    if not documents:
        raise ValueError("LLMTrace split contains no English documents")
    return tuple(documents)

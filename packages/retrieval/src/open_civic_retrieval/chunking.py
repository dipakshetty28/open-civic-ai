from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

CHUNK_POLICY_VERSION = "tabular-v1"


@dataclass(frozen=True)
class Chunk:
    stable_id: str
    title: str
    text: str
    row_context: dict[str, Any]


def record_to_chunk(dataset_external_id: str, index: int, record: dict[str, Any]) -> Chunk:
    canonical = json.dumps(record, sort_keys=True, ensure_ascii=False, default=str)
    digest = hashlib.sha256(f"{dataset_external_id}:{index}:{canonical}".encode()).hexdigest()
    readable = "; ".join(
        f"{key}: {value}" for key, value in record.items() if value not in (None, "")
    )
    return Chunk(
        stable_id=digest,
        title=f"{dataset_external_id} record {index + 1}",
        text=readable[:12_000],
        row_context={
            "source_row": index,
            "record_hash": hashlib.sha256(canonical.encode()).hexdigest(),
        },
    )

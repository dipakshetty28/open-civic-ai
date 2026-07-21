from __future__ import annotations

import csv
import io
import json
from collections.abc import AsyncIterator, Iterable
from typing import Any

from .base import ConnectorError


def decode_text(data: bytes, encodings: Iterable[str] = ("utf-8-sig", "utf-8", "utf-16")) -> str:
    for encoding in encodings:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ConnectorError("Unable to decode source text", code="encoding_error")


async def iter_csv_bytes(
    data: bytes, *, dialect: str | None = None
) -> AsyncIterator[dict[str, Any]]:
    text = decode_text(data)
    sample = text[:8192]
    csv_dialect: Any
    if dialect:
        csv_dialect = csv.get_dialect(dialect)
    else:
        try:
            csv_dialect = csv.Sniffer().sniff(sample)
        except csv.Error:
            csv_dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=csv_dialect)
    if not reader.fieldnames:
        raise ConnectorError("CSV is missing a header row", code="schema_error")
    for row in reader:
        yield {str(key): value for key, value in row.items() if key is not None}


async def iter_json_bytes(data: bytes) -> AsyncIterator[dict[str, Any]]:
    text = decode_text(data)
    stripped = text.lstrip()
    if stripped.startswith("["):
        value = json.loads(text)
        if not isinstance(value, list):
            raise ConnectorError("JSON root must be an array", code="schema_error")
        for row in value:
            if not isinstance(row, dict):
                raise ConnectorError("JSON array entries must be objects", code="schema_error")
            yield row
        return
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ConnectorError(
                f"JSON Lines entry {line_number} is not an object", code="schema_error"
            )
        yield row

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, Protocol

from .base import (
    Connector,
    ConnectorCapabilities,
    ConnectorDataset,
    ConnectorError,
    ConnectorHealth,
    ConnectorResource,
)
from .http import SafeAsyncClient
from .parsing import iter_csv_bytes, iter_json_bytes


class ObjectReader(Protocol):
    async def get_bytes(self, key: str) -> bytes: ...


class FileConnector(Connector):
    connector_version = "file-v1"

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.max_bytes = int(config.get("max_bytes", 100 * 1024 * 1024))
        self.object_reader: ObjectReader | None = config.get("object_reader")
        self.client = SafeAsyncClient(
            timeout=float(config.get("timeout", 30)),
            allowed_hosts=config.get("allowed_hosts", ()),
            transport=config.get("transport"),
        )

    @property
    def capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(incremental=False, private_access=True)

    async def _load(self) -> tuple[bytes, str, str]:
        if key := self.config.get("object_key"):
            if not self.object_reader:
                raise ConnectorError("Object reader is required", code="configuration_error")
            data = await self.object_reader.get_bytes(str(key))
            return data, str(key), str(self.config.get("format", Path(str(key)).suffix.lstrip(".")))
        if url := self.config.get("url"):
            response = await self.client.get(str(url))
            data = response.content
            return data, str(url), str(self.config.get("format", Path(str(url)).suffix.lstrip(".")))
        path = self.config.get("path")
        if not path:
            raise ConnectorError(
                "File source requires object_key, url, or path", code="configuration_error"
            )
        if not self.config.get("allow_local_path", False):
            raise ConnectorError("Local file paths are disabled", code="configuration_error")
        data = Path(str(path)).read_bytes()
        return data, str(path), str(self.config.get("format", Path(str(path)).suffix.lstrip(".")))

    async def health(self) -> ConnectorHealth:
        data, source, _ = await self._load()
        if len(data) > self.max_bytes:
            raise ConnectorError("File exceeds configured maximum", code="size_limit")
        return ConnectorHealth(
            healthy=True, detail=f"Readable file source: {source}", capabilities=self.capabilities
        )

    async def discover(
        self, *, query: str | None = None, limit: int | None = None
    ) -> AsyncIterator[ConnectorDataset]:
        _, source, fmt = await self._load()
        title = str(self.config.get("title") or Path(source).name)
        if not query or query.lower() in title.lower():
            yield ConnectorDataset(
                external_id=source,
                title=title,
                description=self.config.get("description"),
                source_url=source if source.startswith("http") else None,
                metadata={"format": fmt},
                resources=[
                    ConnectorResource(external_id=source, name=title, format=fmt, url=source)
                ],
            )

    async def get_dataset(self, external_id: str) -> ConnectorDataset:
        async for item in self.discover(limit=1):
            return item
        raise ConnectorError("File dataset not found", code="not_found")

    async def iter_records(
        self, external_id: str, *, cursor: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        data, _, fmt = await self._load()
        if len(data) > self.max_bytes:
            raise ConnectorError("File exceeds configured maximum", code="size_limit")
        fmt = fmt.lower()
        if fmt == "csv":
            iterator = iter_csv_bytes(data, dialect=self.config.get("csv_dialect"))
        elif fmt in {"json", "jsonl", "ndjson", "geojson"}:
            iterator = iter_json_bytes(data)
        else:
            raise ConnectorError(f"Unsupported file format: {fmt}", code="unsupported_format")
        skipped = int(cursor or 0)
        index = 0
        async for row in iterator:
            if index >= skipped:
                yield row
            index += 1

    async def close(self) -> None:
        await self.client.close()

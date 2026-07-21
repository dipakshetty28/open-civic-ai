from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urljoin

from .base import (
    Connector,
    ConnectorCapabilities,
    ConnectorDataset,
    ConnectorError,
    ConnectorHealth,
)
from .http import SafeAsyncClient


class GenericRESTConnector(Connector):
    connector_version = "generic-rest-v1"

    def __init__(self, config: dict[str, Any]) -> None:
        self.base_url = str(config["base_url"])
        self.dataset_id = str(config.get("dataset_id", self.base_url))
        self.title = str(config.get("title", self.dataset_id))
        self.records_path = str(config.get("records_path", ""))
        self.items_field = config.get("items_field")
        self.next_field = config.get("next_field")
        self.page_param = str(config.get("page_param", "page"))
        self.page_size_param = str(config.get("page_size_param", "limit"))
        self.page_size = min(int(config.get("page_size", 1000)), 10000)
        headers = {"User-Agent": "OpenCivicAI/1.0", **config.get("headers", {})}
        self.client = SafeAsyncClient(
            timeout=float(config.get("timeout", 30)),
            allowed_hosts=config.get("allowed_hosts", ()),
            headers=headers,
            transport=config.get("transport"),
        )

    @property
    def capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(incremental=bool(self.next_field), private_access=True)

    def _records_url(self) -> str:
        return urljoin(self.base_url.rstrip("/") + "/", self.records_path.lstrip("/"))

    async def health(self) -> ConnectorHealth:
        await self.client.get(self._records_url(), params={self.page_size_param: 1})
        return ConnectorHealth(
            healthy=True, detail="REST endpoint is reachable", capabilities=self.capabilities
        )

    async def discover(
        self, *, query: str | None = None, limit: int | None = None
    ) -> AsyncIterator[ConnectorDataset]:
        if not query or query.lower() in self.title.lower():
            yield ConnectorDataset(
                external_id=self.dataset_id,
                title=self.title,
                description=self.records_path,
                source_url=self._records_url(),
                metadata={"pagination": self.next_field or self.page_param},
            )

    async def get_dataset(self, external_id: str) -> ConnectorDataset:
        if external_id != self.dataset_id:
            raise ConnectorError("Unknown configured REST dataset", code="not_found")
        async for item in self.discover(limit=1):
            return item
        raise ConnectorError("Configured REST dataset unavailable", code="not_found")

    def _extract(self, payload: Any, field: str | None) -> Any:
        current = payload
        if not field:
            return current
        for part in field.split("."):
            if not isinstance(current, dict) or part not in current:
                raise ConnectorError(f"Configured field not found: {field}", code="schema_error")
            current = current[part]
        return current

    async def iter_records(
        self, external_id: str, *, cursor: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        if external_id != self.dataset_id:
            raise ConnectorError("Unknown configured REST dataset", code="not_found")
        page = int(cursor or 1)
        next_url: str | None = self._records_url()
        while next_url:
            params = {self.page_param: page, self.page_size_param: self.page_size}
            response = await self.client.get(next_url, params=params)
            payload = response.json()
            records = self._extract(payload, self.items_field)
            if not isinstance(records, list):
                raise ConnectorError("REST items field is not an array", code="schema_error")
            for row in records:
                if not isinstance(row, dict):
                    raise ConnectorError("REST item is not an object", code="schema_error")
                yield row
            if self.next_field:
                value = self._extract(payload, self.next_field)
                next_url = urljoin(next_url, str(value)) if value else None
            elif len(records) < self.page_size:
                next_url = None
            else:
                page += 1

    async def close(self) -> None:
        await self.client.close()

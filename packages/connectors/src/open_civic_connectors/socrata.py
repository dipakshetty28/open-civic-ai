from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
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


class SocrataConnector(Connector):
    connector_version = "socrata-soda-v1"

    def __init__(self, config: dict[str, Any]) -> None:
        self.base_url = str(config["base_url"]).rstrip("/") + "/"
        headers = {"User-Agent": "OpenCivicAI/1.0"}
        if token := config.get("app_token"):
            headers["X-App-Token"] = str(token)
        if username := config.get("username"):
            headers["Authorization"] = http_basic(str(username), str(config.get("password", "")))
        self.page_size = min(int(config.get("page_size", 5000)), 50000)
        self.client = SafeAsyncClient(
            timeout=float(config.get("timeout", 30)),
            allowed_hosts=config.get("allowed_hosts", ()),
            headers=headers,
            transport=config.get("transport"),
        )

    @property
    def capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(incremental=True, private_access=True, geospatial=True)

    async def health(self) -> ConnectorHealth:
        await self.client.get(urljoin(self.base_url, "api/catalog/v1"), params={"limit": 1})
        return ConnectorHealth(
            healthy=True, detail="Socrata catalog is reachable", capabilities=self.capabilities
        )

    def _dataset(self, item: dict[str, Any]) -> ConnectorDataset:
        resource = item.get("resource", item)
        metadata = item.get("metadata", {})
        identifier = str(resource.get("id") or item.get("id"))
        updated = resource.get("updatedAt") or metadata.get("updatedAt")
        modified = None
        if updated:
            try:
                modified = datetime.fromisoformat(str(updated).replace("Z", "+00:00"))
            except ValueError:
                modified = None
        return ConnectorDataset(
            external_id=identifier,
            title=str(resource.get("name") or identifier),
            description=resource.get("description"),
            modified_at=modified,
            license=metadata.get("license") or resource.get("license"),
            source_url=urljoin(self.base_url, f"d/{identifier}"),
            metadata=item,
        )

    async def discover(
        self, *, query: str | None = None, limit: int | None = None
    ) -> AsyncIterator[ConnectorDataset]:
        offset = 0
        yielded = 0
        while True:
            params: dict[str, Any] = {"limit": min(self.page_size, 1000), "offset": offset}
            if query:
                params["search_context"] = query
                params["q"] = query
            response = await self.client.get(
                urljoin(self.base_url, "api/catalog/v1"), params=params
            )
            payload = response.json()
            items = payload.get("results", [])
            if not isinstance(items, list):
                raise ConnectorError(
                    "Socrata catalog results are malformed", code="malformed_response"
                )
            for item in items:
                yield self._dataset(item)
                yielded += 1
                if limit is not None and yielded >= limit:
                    return
            offset += len(items)
            if not items or offset >= int(payload.get("resultSetSize", offset)):
                return

    async def get_dataset(self, external_id: str) -> ConnectorDataset:
        response = await self.client.get(urljoin(self.base_url, f"api/views/{external_id}"))
        payload = response.json()
        if not isinstance(payload, dict):
            raise ConnectorError("Socrata metadata is malformed", code="malformed_response")
        return self._dataset({"resource": payload, "metadata": payload.get("metadata", {})})

    async def iter_records(
        self, external_id: str, *, cursor: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        offset = int(cursor or 0)
        while True:
            response = await self.client.get(
                urljoin(self.base_url, f"resource/{external_id}.json"),
                params={"$limit": self.page_size, "$offset": offset, "$order": ":id"},
            )
            records = response.json()
            if not isinstance(records, list):
                raise ConnectorError("Socrata records are malformed", code="malformed_response")
            for row in records:
                if not isinstance(row, dict):
                    raise ConnectorError("Socrata row is not an object", code="malformed_response")
                yield row
            offset += len(records)
            if len(records) < self.page_size:
                return

    async def close(self) -> None:
        await self.client.close()


def http_basic(username: str, password: str) -> str:
    import base64

    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return f"Basic {token}"

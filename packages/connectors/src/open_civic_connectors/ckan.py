from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any
from urllib.parse import urljoin

from pydantic import BaseModel, ValidationError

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


class _ActionResponse(BaseModel):
    success: bool
    result: Any


class CKANConnector(Connector):
    connector_version = "ckan-2.x-v1"

    def __init__(self, config: dict[str, Any]) -> None:
        self.base_url = str(config["base_url"]).rstrip("/") + "/"
        headers = {"User-Agent": "OpenCivicAI/1.0"}
        if token := config.get("api_token"):
            headers["Authorization"] = str(token)
        self.page_size = min(int(config.get("page_size", 100)), 1000)
        self.organization = config.get("organization")
        self.group = config.get("group")
        self.client = SafeAsyncClient(
            timeout=float(config.get("timeout", 30)),
            allowed_hosts=config.get("allowed_hosts", ()),
            headers=headers,
            transport=config.get("transport"),
        )

    @property
    def capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(
            incremental=True,
            private_access=True,
            geospatial=True,
        )

    def _action_url(self, action: str) -> str:
        return urljoin(self.base_url, f"api/3/action/{action}")

    async def _action(self, action: str, params: dict[str, Any] | None = None) -> Any:
        response = await self.client.get(self._action_url(action), params=params)
        try:
            parsed = _ActionResponse.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise ConnectorError(
                "Malformed CKAN Action API response", code="malformed_response"
            ) from exc
        if not parsed.success:
            raise ConnectorError(f"CKAN action failed: {action}", code="source_error")
        return parsed.result

    async def health(self) -> ConnectorHealth:
        result = await self._action("status_show")
        return ConnectorHealth(
            healthy=True,
            detail=f"CKAN {result.get('ckan_version', 'unknown')} is reachable",
            capabilities=self.capabilities,
        )

    def _dataset(self, package: dict[str, Any]) -> ConnectorDataset:
        resources = [
            ConnectorResource(
                external_id=str(resource.get("id", "")),
                name=str(resource.get("name") or resource.get("id") or "resource"),
                format=resource.get("format"),
                url=resource.get("url"),
                metadata=resource,
            )
            for resource in package.get("resources", [])
        ]
        modified = package.get("metadata_modified")
        return ConnectorDataset(
            external_id=str(package["id"]),
            title=str(package.get("title") or package.get("name") or package["id"]),
            description=package.get("notes"),
            modified_at=datetime.fromisoformat(modified.replace("Z", "+00:00"))
            if modified
            else None,
            license=package.get("license_title") or package.get("license_id"),
            source_url=urljoin(self.base_url, f"dataset/{package.get('name', package['id'])}"),
            metadata={
                key: value for key, value in package.items() if key not in {"resources", "notes"}
            },
            resources=resources,
        )

    async def discover(
        self, *, query: str | None = None, limit: int | None = None
    ) -> AsyncIterator[ConnectorDataset]:
        start = 0
        yielded = 0
        filters: list[str] = []
        if self.organization:
            filters.append(f"organization:{self.organization}")
        if self.group:
            filters.append(f"groups:{self.group}")
        params: dict[str, Any] = {"rows": self.page_size}
        if query:
            params["q"] = query
        if filters:
            params["fq"] = " AND ".join(filters)
        while True:
            params["start"] = start
            result = await self._action("package_search", params)
            items = result.get("results")
            if not isinstance(items, list):
                raise ConnectorError(
                    "CKAN package_search missing results", code="malformed_response"
                )
            for item in items:
                yield self._dataset(item)
                yielded += 1
                if limit is not None and yielded >= limit:
                    return
            start += len(items)
            if not items or start >= int(result.get("count", start)):
                return

    async def get_dataset(self, external_id: str) -> ConnectorDataset:
        result = await self._action("package_show", {"id": external_id})
        if not isinstance(result, dict):
            raise ConnectorError(
                "CKAN package_show returned invalid data", code="malformed_response"
            )
        return self._dataset(result)

    async def iter_records(
        self, external_id: str, *, cursor: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        dataset = await self.get_dataset(external_id)
        for resource in dataset.resources:
            if resource.metadata.get("datastore_active"):
                offset = int(cursor or 0)
                while True:
                    result = await self._action(
                        "datastore_search",
                        {
                            "resource_id": resource.external_id,
                            "limit": self.page_size,
                            "offset": offset,
                        },
                    )
                    records = result.get("records", [])
                    if not isinstance(records, list):
                        raise ConnectorError(
                            "CKAN DataStore records are malformed", code="malformed_response"
                        )
                    for row in records:
                        yield {"_resource_id": resource.external_id, **row}
                    offset += len(records)
                    if not records or offset >= int(result.get("total", offset)):
                        break
                continue
            if not resource.url:
                continue
            fmt = (resource.format or "").lower()
            if fmt not in {"csv", "json", "geojson", "jsonl", "ndjson"}:
                continue
            response = await self.client.get(resource.url)
            iterator = (
                iter_csv_bytes(response.content)
                if fmt == "csv"
                else iter_json_bytes(response.content)
            )
            async for row in iterator:
                yield {"_resource_id": resource.external_id, **row}

    async def close(self) -> None:
        await self.client.close()

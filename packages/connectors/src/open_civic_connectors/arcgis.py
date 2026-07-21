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
    ConnectorResource,
)
from .http import SafeAsyncClient


class ArcGISConnector(Connector):
    connector_version = "arcgis-rest-v1"

    def __init__(self, config: dict[str, Any]) -> None:
        self.base_url = str(config["base_url"]).rstrip("/")
        self.token = config.get("token")
        self.page_size = min(int(config.get("page_size", 1000)), 2000)
        self.client = SafeAsyncClient(
            timeout=float(config.get("timeout", 30)),
            allowed_hosts=config.get("allowed_hosts", ()),
            headers={"User-Agent": "OpenCivicAI/1.0"},
            transport=config.get("transport"),
        )

    @property
    def capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(
            incremental=True,
            private_access=True,
            geospatial=True,
            attachments=True,
        )

    def _params(self, **extra: Any) -> dict[str, Any]:
        params = {"f": "json", **extra}
        if self.token:
            params["token"] = self.token
        return params

    async def _json(self, url: str, **params: Any) -> dict[str, Any]:
        response = await self.client.get(url, params=self._params(**params))
        payload = response.json()
        if not isinstance(payload, dict):
            raise ConnectorError("ArcGIS response is malformed", code="malformed_response")
        if "error" in payload:
            detail = payload["error"].get("message", "ArcGIS service error")
            raise ConnectorError(detail, code="source_error", retryable=False)
        return payload

    async def health(self) -> ConnectorHealth:
        await self._json(self.base_url)
        return ConnectorHealth(
            healthy=True, detail="ArcGIS REST service is reachable", capabilities=self.capabilities
        )

    def _dataset_from_service(self, payload: dict[str, Any]) -> ConnectorDataset:
        layers = payload.get("layers", [])
        resources = [
            ConnectorResource(
                external_id=str(layer["id"]),
                name=str(layer.get("name") or layer["id"]),
                format="FeatureServer",
                url=f"{self.base_url}/{layer['id']}",
                metadata=layer,
            )
            for layer in layers
        ]
        return ConnectorDataset(
            external_id=self.base_url,
            title=str(
                payload.get("serviceDescription") or payload.get("name") or "ArcGIS Feature Service"
            ),
            description=payload.get("description"),
            source_url=self.base_url,
            metadata=payload,
            resources=resources,
        )

    async def discover(
        self, *, query: str | None = None, limit: int | None = None
    ) -> AsyncIterator[ConnectorDataset]:
        payload = await self._json(self.base_url)
        dataset = self._dataset_from_service(payload)
        if (
            query
            and query.lower() not in (dataset.title + " " + (dataset.description or "")).lower()
        ):
            return
        yield dataset

    async def get_dataset(self, external_id: str) -> ConnectorDataset:
        payload = await self._json(external_id if external_id.startswith("http") else self.base_url)
        return self._dataset_from_service(payload)

    async def iter_records(
        self, external_id: str, *, cursor: str | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        dataset = await self.get_dataset(external_id)
        for layer in dataset.resources:
            layer_url = layer.url or f"{self.base_url}/{layer.external_id}"
            layer_meta = await self._json(layer_url)
            max_count = min(int(layer_meta.get("maxRecordCount", self.page_size)), self.page_size)
            offset = int(cursor or 0)
            while True:
                payload = await self._json(
                    urljoin(layer_url.rstrip("/") + "/", "query"),
                    where="1=1",
                    outFields="*",
                    returnGeometry="true",
                    outSR="4326",
                    resultOffset=offset,
                    resultRecordCount=max_count,
                )
                features = payload.get("features", [])
                if not isinstance(features, list):
                    raise ConnectorError("ArcGIS features are malformed", code="malformed_response")
                for feature in features:
                    attributes = dict(feature.get("attributes") or {})
                    yield {
                        "_layer_id": layer.external_id,
                        "_geometry": feature.get("geometry"),
                        "_spatial_reference": payload.get("spatialReference")
                        or layer_meta.get("extent", {}).get("spatialReference"),
                        **attributes,
                    }
                offset += len(features)
                if not features or not payload.get("exceededTransferLimit", False):
                    break

    async def close(self) -> None:
        await self.client.close()

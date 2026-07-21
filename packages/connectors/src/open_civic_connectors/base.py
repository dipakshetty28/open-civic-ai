from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Callable
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ConnectorError(RuntimeError):
    def __init__(
        self, message: str, *, code: str = "connector_error", retryable: bool = False
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class ConnectorCapabilities(BaseModel):
    discovery: bool = True
    metadata: bool = True
    schema_inspection: bool = True
    pagination: bool = True
    incremental: bool = False
    private_access: bool = False
    streaming: bool = True
    geospatial: bool = False
    attachments: bool = False


class ConnectorResource(BaseModel):
    external_id: str
    name: str
    format: str | None = None
    url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConnectorDataset(BaseModel):
    external_id: str
    title: str
    description: str | None = None
    modified_at: datetime | None = None
    license: str | None = None
    source_url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    resources: list[ConnectorResource] = Field(default_factory=list)


class ConnectorHealth(BaseModel):
    healthy: bool
    detail: str
    capabilities: ConnectorCapabilities


class Connector(ABC):
    connector_version = "1"

    @property
    @abstractmethod
    def capabilities(self) -> ConnectorCapabilities:
        raise NotImplementedError

    @abstractmethod
    async def health(self) -> ConnectorHealth:
        raise NotImplementedError

    @abstractmethod
    async def discover(
        self,
        *,
        query: str | None = None,
        limit: int | None = None,
    ) -> AsyncIterator[ConnectorDataset]:
        raise NotImplementedError
        yield  # pragma: no cover

    @abstractmethod
    async def get_dataset(self, external_id: str) -> ConnectorDataset:
        raise NotImplementedError

    @abstractmethod
    async def iter_records(
        self,
        external_id: str,
        *,
        cursor: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        raise NotImplementedError
        yield  # pragma: no cover

    async def close(self) -> None:
        return None


ConnectorFactory = Callable[[dict[str, Any]], Connector]


class ConnectorRegistry:
    def __init__(self) -> None:
        self._factories: dict[str, ConnectorFactory] = {}

    def register(self, source_type: str, factory: ConnectorFactory) -> None:
        if source_type in self._factories:
            raise ValueError(f"connector already registered: {source_type}")
        self._factories[source_type] = factory

    def create(self, source_type: str, config: dict[str, Any]) -> Connector:
        try:
            factory = self._factories[source_type]
        except KeyError as exc:
            raise ConnectorError(
                f"Unsupported connector type: {source_type}", code="unsupported"
            ) from exc
        return factory(config)

    def supported_types(self) -> list[str]:
        return sorted(self._factories)

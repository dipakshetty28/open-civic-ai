from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, cast

from fastapi import APIRouter, Depends, Request
from open_civic_connectors.base import Connector
from open_civic_domain.authorization import Permission
from open_civic_domain.models import AuditEvent, SourceConnection
from open_civic_domain.schemas import (
    ConnectionTestResult,
    DiscoveredDataset,
    SourceCreate,
    SourceRead,
    SourceUpdate,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..errors import APIError
from ..security import enforce_source_access, get_session, require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}/sources", tags=["sources"])


def _public_config(config: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in config.items()
        if not any(
            secret in key.lower()
            for secret in ("password", "secret", "token", "key", "authorization")
        )
    }


def _read(source: SourceConnection) -> SourceRead:
    return SourceRead(
        id=source.id,
        workspace_id=source.workspace_id,
        name=source.name,
        source_type=source.source_type,
        base_url=source.base_url,
        config=_public_config(source.config),
        enabled=source.enabled,
        health_status=source.health_status,
        last_checked_at=source.last_checked_at,
        sync_policy=source.sync_policy,
        version=source.version,
    )


@router.get("", response_model=list[SourceRead], operation_id="listSources")
async def list_sources(
    workspace_id: uuid.UUID,
    identity: RequestIdentity = Depends(require_permission(Permission.SOURCE_READ)),
    session: AsyncSession = Depends(get_session),
) -> list[SourceRead]:
    statement = select(SourceConnection).where(SourceConnection.workspace_id == workspace_id)
    if identity.allowed_source_ids is not None:
        statement = statement.where(SourceConnection.id.in_(identity.allowed_source_ids))
    sources = (await session.scalars(statement.order_by(SourceConnection.name))).all()
    return [_read(source) for source in sources]


@router.post("", response_model=SourceRead, status_code=201, operation_id="createSource")
async def create_source(
    workspace_id: uuid.UUID,
    payload: SourceCreate,
    identity: RequestIdentity = Depends(require_permission(Permission.SOURCE_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> SourceRead:
    source = SourceConnection(
        workspace_id=workspace_id,
        name=payload.name,
        source_type=payload.source_type.value,
        base_url=str(payload.base_url) if payload.base_url else None,
        config=payload.config,
        secret_reference=payload.secret_reference,
        sync_policy=payload.sync_policy,
    )
    session.add(source)
    await session.flush()
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="source.created",
            target_type="source",
            target_id=str(source.id),
            metadata_json={"source_type": source.source_type},
        )
    )
    return _read(source)


@router.patch("/{source_id}", response_model=SourceRead, operation_id="updateSource")
async def update_source(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    payload: SourceUpdate,
    identity: RequestIdentity = Depends(require_permission(Permission.SOURCE_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> SourceRead:
    source = await session.scalar(
        select(SourceConnection).where(
            SourceConnection.id == source_id, SourceConnection.workspace_id == workspace_id
        )
    )
    if source is None:
        raise APIError(404, "Source not found", "No source exists in this workspace")
    enforce_source_access(identity, source.id)
    if source.version != payload.version:
        raise APIError(409, "Version conflict", "Reload the source and retry")
    for field in ("name", "config", "secret_reference", "enabled", "sync_policy"):
        value = getattr(payload, field)
        if value is not None:
            setattr(source, field, value)
    if payload.base_url is not None:
        source.base_url = str(payload.base_url)
    source.version += 1
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="source.updated",
            target_type="source",
            target_id=str(source.id),
            metadata_json={"version": source.version},
        )
    )
    return _read(source)


async def _connector(request: Request, source: SourceConnection) -> Connector:
    secret_config = await request.app.state.services.secrets.resolve(source.secret_reference)
    config = {**source.config, **secret_config, "base_url": source.base_url}
    return cast(Connector, request.app.state.services.registry.create(source.source_type, config))


@router.post("/{source_id}/test", response_model=ConnectionTestResult, operation_id="testSource")
async def test_source(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    request: Request,
    identity: RequestIdentity = Depends(require_permission(Permission.SOURCE_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> ConnectionTestResult:
    source = await session.scalar(
        select(SourceConnection).where(
            SourceConnection.id == source_id, SourceConnection.workspace_id == workspace_id
        )
    )
    if source is None:
        raise APIError(404, "Source not found", "No source exists in this workspace")
    enforce_source_access(identity, source.id)
    connector = await _connector(request, source)
    started = time.perf_counter()
    try:
        health = await connector.health()
        source.health_status = "healthy" if health.healthy else "unhealthy"
        detail = health.detail
        healthy = health.healthy
        capabilities = health.capabilities.model_dump()
    except Exception as exc:
        source.health_status = "unhealthy"
        detail = f"Connectivity failed: {type(exc).__name__}"
        capabilities = {}
        healthy = False
    finally:
        source.last_checked_at = datetime.now(timezone.utc)
        await connector.close()
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="source.connectivity_tested",
            target_type="source",
            target_id=str(source.id),
            metadata_json={"healthy": healthy},
        )
    )
    return ConnectionTestResult(
        healthy=healthy,
        latency_ms=int((time.perf_counter() - started) * 1000),
        capabilities=capabilities,
        detail=detail,
    )


@router.get(
    "/{source_id}/discover", response_model=list[DiscoveredDataset], operation_id="discoverDatasets"
)
async def discover(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    request: Request,
    identity: RequestIdentity = Depends(require_permission(Permission.SOURCE_READ)),
    session: AsyncSession = Depends(get_session),
    query: str | None = None,
    limit: int = 50,
) -> list[DiscoveredDataset]:
    source = await session.scalar(
        select(SourceConnection).where(
            SourceConnection.id == source_id, SourceConnection.workspace_id == workspace_id
        )
    )
    if source is None:
        raise APIError(404, "Source not found", "No source exists in this workspace")
    enforce_source_access(identity, source.id)
    connector = await _connector(request, source)
    try:
        rows = []
        async for descriptor in connector.discover(query=query, limit=min(max(limit, 1), 200)):
            rows.append(
                DiscoveredDataset(
                    external_id=descriptor.external_id,
                    title=descriptor.title,
                    description=descriptor.description,
                    modified_at=descriptor.modified_at,
                    license=descriptor.license,
                    source_url=descriptor.source_url,
                    metadata=descriptor.metadata,
                )
            )
        return rows
    finally:
        await connector.close()

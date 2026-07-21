from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from open_civic_domain.api_keys import generate_api_key
from open_civic_domain.authorization import Permission
from open_civic_domain.models import ApiKey, AuditEvent
from open_civic_domain.schemas import ApiKeyCreate, ApiKeyCreated
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..errors import APIError
from ..security import get_session, require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}/api-keys", tags=["api-keys"])


@router.get("", operation_id="listApiKeys")
async def list_api_keys(
    workspace_id: uuid.UUID,
    _: RequestIdentity = Depends(require_permission(Permission.API_KEY_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rows = (
        await session.scalars(
            select(ApiKey)
            .where(ApiKey.workspace_id == workspace_id)
            .order_by(ApiKey.created_at.desc())
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "name": row.name,
            "prefix": row.prefix,
            "scopes": row.scopes,
            "all_sources": row.all_sources,
            "source_ids": row.source_ids,
            "expires_at": row.expires_at,
            "last_used_at": row.last_used_at,
            "revoked_at": row.revoked_at,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.post("", response_model=ApiKeyCreated, status_code=201, operation_id="createApiKey")
async def create_api_key(
    workspace_id: uuid.UUID,
    payload: ApiKeyCreate,
    identity: RequestIdentity = Depends(require_permission(Permission.API_KEY_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> ApiKeyCreated:
    generated = generate_api_key()
    record = ApiKey(
        workspace_id=workspace_id,
        name=payload.name,
        prefix=generated.prefix,
        secret_hash=generated.digest,
        salt=generated.salt,
        scopes=payload.scopes,
        all_sources=payload.all_sources,
        source_ids=[str(value) for value in payload.source_ids],
        expires_at=payload.expires_at,
        created_by_user_id=identity.user_id,
    )
    session.add(record)
    await session.flush()
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="api_key.created",
            target_type="api_key",
            target_id=str(record.id),
            metadata_json={
                "prefix": record.prefix,
                "scopes": record.scopes,
                "all_sources": record.all_sources,
                "source_ids": record.source_ids,
            },
        )
    )
    return ApiKeyCreated(
        id=record.id,
        name=record.name,
        prefix=record.prefix,
        plaintext=generated.plaintext,
        scopes=record.scopes,
        all_sources=record.all_sources,
        source_ids=[uuid.UUID(value) for value in record.source_ids],
        expires_at=record.expires_at,
    )


@router.delete("/{key_id}", status_code=204, operation_id="revokeApiKey")
async def revoke_api_key(
    workspace_id: uuid.UUID,
    key_id: uuid.UUID,
    identity: RequestIdentity = Depends(require_permission(Permission.API_KEY_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> None:
    record = await session.scalar(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.workspace_id == workspace_id)
    )
    if record is None:
        raise APIError(404, "API key not found", "No API key exists in this workspace")
    record.revoked_at = datetime.now(timezone.utc)
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="api_key.revoked",
            target_type="api_key",
            target_id=str(record.id),
            metadata_json={"prefix": record.prefix},
        )
    )

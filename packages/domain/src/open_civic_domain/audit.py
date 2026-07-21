from __future__ import annotations

import hashlib
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from .models import AuditEvent


async def record_audit(
    session: AsyncSession,
    *,
    action: str,
    target_type: str,
    workspace_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    target_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    correlation_id: str | None = None,
    source_ip: str | None = None,
) -> AuditEvent:
    source_ip_hash = None
    if source_ip:
        source_ip_hash = hashlib.sha256(source_ip.encode()).hexdigest()
    event = AuditEvent(
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        metadata_json=metadata or {},
        correlation_id=correlation_id,
        source_ip_hash=source_ip_hash,
    )
    session.add(event)
    await session.flush()
    return event

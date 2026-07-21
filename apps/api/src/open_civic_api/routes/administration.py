from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from open_civic_domain.authorization import Permission
from open_civic_domain.models import (
    AuditEvent,
    Dataset,
    EvaluationRun,
    IngestionJob,
    SourceConnection,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..security import get_session, require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}/admin", tags=["administration"])


@router.get("/overview", operation_id="adminOverview")
async def overview(
    workspace_id: uuid.UUID,
    _: RequestIdentity = Depends(require_permission(Permission.OPERATIONS_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    source_count = int(
        await session.scalar(
            select(func.count())
            .select_from(SourceConnection)
            .where(SourceConnection.workspace_id == workspace_id)
        )
        or 0
    )
    dataset_count = int(
        await session.scalar(
            select(func.count()).select_from(Dataset).where(Dataset.workspace_id == workspace_id)
        )
        or 0
    )

    job_states = (
        await session.execute(
            select(IngestionJob.state, func.count())
            .where(IngestionJob.workspace_id == workspace_id)
            .group_by(IngestionJob.state)
        )
    ).all()
    return {
        "sources": source_count,
        "datasets": dataset_count,
        "jobs_by_state": {str(state): int(total) for state, total in job_states},
        "latest_evaluation": None,
    }


@router.get("/audit", operation_id="listAuditEvents")
async def audit(
    workspace_id: uuid.UUID,
    _: RequestIdentity = Depends(require_permission(Permission.AUDIT_READ)),
    session: AsyncSession = Depends(get_session),
    limit: int = 100,
) -> list[dict[str, Any]]:
    rows = (
        await session.scalars(
            select(AuditEvent)
            .where(AuditEvent.workspace_id == workspace_id)
            .order_by(AuditEvent.created_at.desc())
            .limit(min(max(limit, 1), 500))
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "action": row.action,
            "target_type": row.target_type,
            "target_id": row.target_id,
            "metadata": row.metadata_json,
            "correlation_id": row.correlation_id,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.get("/evaluations", operation_id="listEvaluations")
async def evaluations(
    workspace_id: uuid.UUID,
    _: RequestIdentity = Depends(require_permission(Permission.EVALUATION_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    rows = (
        await session.scalars(
            select(EvaluationRun)
            .where(
                (EvaluationRun.workspace_id == workspace_id)
                | (EvaluationRun.workspace_id.is_(None))
            )
            .order_by(EvaluationRun.created_at.desc())
            .limit(100)
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "suite": row.suite,
            "status": row.status,
            "metrics": row.metrics,
            "code_version": row.code_version,
            "model_version": row.model_version,
            "created_at": row.created_at,
        }
        for row in rows
    ]

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from open_civic_domain.authorization import Permission
from open_civic_domain.enums import JobState
from open_civic_domain.models import AuditEvent, IngestionJob, SourceConnection
from open_civic_domain.schemas import IngestionRequest, JobRead
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..errors import APIError
from ..security import enforce_source_access, get_session, require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["ingestion"])


@router.post(
    "/sources/{source_id}/ingestions",
    response_model=JobRead,
    status_code=202,
    operation_id="submitIngestion",
)
async def submit(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    payload: IngestionRequest,
    request: Request,
    identity: RequestIdentity = Depends(require_permission(Permission.DATASET_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> JobRead:
    source = await session.scalar(
        select(SourceConnection).where(
            SourceConnection.id == source_id,
            SourceConnection.workspace_id == workspace_id,
            SourceConnection.enabled.is_(True),
        )
    )
    if source is None:
        raise APIError(404, "Source not found", "Source is missing or disabled")
    enforce_source_access(identity, source.id)
    existing = await session.scalar(
        select(IngestionJob).where(
            IngestionJob.workspace_id == workspace_id,
            IngestionJob.idempotency_key == payload.idempotency_key,
        )
    )
    if existing:
        return JobRead.model_validate(existing)
    job = IngestionJob(
        workspace_id=workspace_id,
        source_id=source_id,
        external_dataset_id=payload.external_dataset_id,
        idempotency_key=payload.idempotency_key,
        payload=payload.options,
    )
    session.add(job)
    await session.flush()
    await request.app.state.services.queue.send(
        {
            "schema_version": 1,
            "event_type": "ingestion.requested",
            "job_id": str(job.id),
            "workspace_id": str(workspace_id),
        },
        deduplication_key=payload.idempotency_key,
    )
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="ingestion.requested",
            target_type="ingestion_job",
            target_id=str(job.id),
            metadata_json={
                "source_id": str(source_id),
                "external_dataset_id": payload.external_dataset_id,
            },
        )
    )
    return JobRead.model_validate(job)


@router.get("/ingestions", response_model=list[JobRead], operation_id="listIngestions")
async def list_jobs(
    workspace_id: uuid.UUID,
    identity: RequestIdentity = Depends(require_permission(Permission.DATASET_READ)),
    session: AsyncSession = Depends(get_session),
    state: JobState | None = None,
) -> list[JobRead]:
    statement = select(IngestionJob).where(IngestionJob.workspace_id == workspace_id)
    if identity.allowed_source_ids is not None:
        statement = statement.where(IngestionJob.source_id.in_(identity.allowed_source_ids))
    if state:
        statement = statement.where(IngestionJob.state == state.value)
    return [
        JobRead.model_validate(job)
        for job in (
            await session.scalars(statement.order_by(IngestionJob.created_at.desc()).limit(200))
        ).all()
    ]


@router.get("/ingestions/{job_id}", response_model=JobRead, operation_id="getIngestion")
async def get_job(
    workspace_id: uuid.UUID,
    job_id: uuid.UUID,
    identity: RequestIdentity = Depends(require_permission(Permission.DATASET_READ)),
    session: AsyncSession = Depends(get_session),
) -> JobRead:
    job = await session.scalar(
        select(IngestionJob).where(
            IngestionJob.id == job_id,
            IngestionJob.workspace_id == workspace_id,
            *(
                [IngestionJob.source_id.in_(identity.allowed_source_ids)]
                if identity.allowed_source_ids is not None
                else []
            ),
        )
    )
    if job is None:
        raise APIError(404, "Ingestion not found", "No ingestion job exists in this workspace")
    return JobRead.model_validate(job)


@router.post("/ingestions/{job_id}/cancel", response_model=JobRead, operation_id="cancelIngestion")
async def cancel(
    workspace_id: uuid.UUID,
    job_id: uuid.UUID,
    identity: RequestIdentity = Depends(require_permission(Permission.DATASET_MANAGE)),
    session: AsyncSession = Depends(get_session),
) -> JobRead:
    from datetime import datetime, timezone

    job = await session.scalar(
        select(IngestionJob).where(
            IngestionJob.id == job_id, IngestionJob.workspace_id == workspace_id
        )
    )
    if job is None:
        raise APIError(404, "Ingestion not found", "No ingestion job exists in this workspace")
    enforce_source_access(identity, job.source_id)
    if job.state in {JobState.SUCCEEDED.value, JobState.FAILED.value, JobState.CANCELLED.value}:
        raise APIError(409, "Cannot cancel", "Job is already terminal")
    job.state = JobState.CANCELLED.value
    job.cancelled_at = datetime.now(timezone.utc)
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="ingestion.cancelled",
            target_type="ingestion_job",
            target_id=str(job.id),
            metadata_json={},
        )
    )
    return JobRead.model_validate(job)

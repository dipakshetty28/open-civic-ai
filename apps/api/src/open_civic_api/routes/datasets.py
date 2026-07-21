from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from open_civic_domain.authorization import Permission
from open_civic_domain.models import Dataset, DatasetVersion, RawArtifact, SearchDocument
from open_civic_domain.schemas import DatasetRead
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..errors import APIError
from ..security import get_session, require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}/datasets", tags=["datasets"])


@router.get("", response_model=list[DatasetRead], operation_id="listDatasets")
async def list_datasets(
    workspace_id: uuid.UUID,
    identity: RequestIdentity = Depends(require_permission(Permission.DATASET_READ)),
    session: AsyncSession = Depends(get_session),
    published: bool | None = None,
) -> list[DatasetRead]:
    statement = select(Dataset).where(Dataset.workspace_id == workspace_id)
    if identity.allowed_source_ids is not None:
        statement = statement.where(Dataset.source_id.in_(identity.allowed_source_ids))
    if published is not None:
        statement = statement.where(Dataset.published == published)
    return [
        DatasetRead.model_validate(item)
        for item in (await session.scalars(statement.order_by(Dataset.title))).all()
    ]


@router.get("/{dataset_id}", operation_id="getDataset")
async def get_dataset(
    workspace_id: uuid.UUID,
    dataset_id: uuid.UUID,
    identity: RequestIdentity = Depends(require_permission(Permission.DATASET_READ)),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    statement = select(Dataset).where(
        Dataset.id == dataset_id, Dataset.workspace_id == workspace_id
    )
    if identity.allowed_source_ids is not None:
        statement = statement.where(Dataset.source_id.in_(identity.allowed_source_ids))
    dataset = await session.scalar(statement)
    if dataset is None:
        raise APIError(404, "Dataset not found", "No dataset exists in this workspace")
    versions = (
        await session.scalars(
            select(DatasetVersion)
            .where(DatasetVersion.dataset_id == dataset.id)
            .order_by(DatasetVersion.version_number.desc())
        )
    ).all()
    return {
        "dataset": DatasetRead.model_validate(dataset).model_dump(mode="json"),
        "versions": [
            {
                "id": str(v.id),
                "version_number": v.version_number,
                "checksum": v.checksum,
                "record_count": v.record_count,
                "schema_profile": v.schema_profile,
                "published_at": v.published_at.isoformat() if v.published_at else None,
                "index_version": v.index_version,
                "evaluation_result": v.evaluation_result,
            }
            for v in versions
        ],
    }


@router.get("/{dataset_id}/lineage", operation_id="getDatasetLineage")
async def lineage(
    workspace_id: uuid.UUID,
    dataset_id: uuid.UUID,
    identity: RequestIdentity = Depends(require_permission(Permission.DATASET_READ)),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    statement = select(Dataset).where(
        Dataset.id == dataset_id, Dataset.workspace_id == workspace_id
    )
    if identity.allowed_source_ids is not None:
        statement = statement.where(Dataset.source_id.in_(identity.allowed_source_ids))
    dataset = await session.scalar(statement)
    if dataset is None:
        raise APIError(404, "Dataset not found", "No dataset exists in this workspace")
    versions = (
        await session.scalars(select(DatasetVersion).where(DatasetVersion.dataset_id == dataset_id))
    ).all()
    output = []
    for version in versions:
        artifacts = (
            await session.scalars(
                select(RawArtifact).where(RawArtifact.dataset_version_id == version.id)
            )
        ).all()
        count = len(
            (
                await session.scalars(
                    select(SearchDocument.id).where(SearchDocument.dataset_version_id == version.id)
                )
            ).all()
        )
        output.append(
            {
                "dataset_version_id": str(version.id),
                "checksum": version.checksum,
                "transformation_version": version.transformation_version,
                "index_version": version.index_version,
                "raw_artifacts": [
                    {"object_key": a.object_key, "checksum": a.checksum, "byte_size": a.byte_size}
                    for a in artifacts
                ],
                "search_document_count": count,
            }
        )
    return {
        "dataset_id": str(dataset_id),
        "active_version_id": str(dataset.active_version_id) if dataset.active_version_id else None,
        "versions": output,
    }

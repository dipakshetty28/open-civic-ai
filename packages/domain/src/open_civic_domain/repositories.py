from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import TypeVar, cast

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Dataset, IngestionJob, Membership, SourceConnection, Workspace

T = TypeVar("T")


class TenantScopeRequired(ValueError):
    pass


def require_workspace(workspace_id: uuid.UUID | None) -> uuid.UUID:
    if workspace_id is None:
        raise TenantScopeRequired("workspace context is required")
    return workspace_id


class WorkspaceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_user(self, user_id: uuid.UUID) -> Sequence[tuple[Workspace, Membership]]:
        result = await self.session.execute(
            select(Workspace, Membership)
            .join(Membership, Membership.workspace_id == Workspace.id)
            .where(Membership.user_id == user_id, Workspace.status == "active")
            .order_by(Workspace.name)
        )
        return result.tuples().all()


class TenantRepository:
    def __init__(self, session: AsyncSession, workspace_id: uuid.UUID | None) -> None:
        self.session = session
        self.workspace_id = require_workspace(workspace_id)

    def scoped(self, statement: Select[tuple[T]], model: type[T]) -> Select[tuple[T]]:
        workspace_column = getattr(model, "workspace_id", None)
        if workspace_column is None:
            raise TypeError(f"{model.__name__} is not tenant-owned")
        return statement.where(workspace_column == self.workspace_id)

    async def source(self, source_id: uuid.UUID) -> SourceConnection | None:
        return cast(
            SourceConnection | None,
            await self.session.scalar(
                select(SourceConnection).where(
                    SourceConnection.id == source_id,
                    SourceConnection.workspace_id == self.workspace_id,
                )
            ),
        )

    async def dataset(self, dataset_id: uuid.UUID) -> Dataset | None:
        return cast(
            Dataset | None,
            await self.session.scalar(
                select(Dataset).where(
                    Dataset.id == dataset_id,
                    Dataset.workspace_id == self.workspace_id,
                )
            ),
        )

    async def job(self, job_id: uuid.UUID) -> IngestionJob | None:
        return cast(
            IngestionJob | None,
            await self.session.scalar(
                select(IngestionJob).where(
                    IngestionJob.id == job_id,
                    IngestionJob.workspace_id == self.workspace_id,
                )
            ),
        )

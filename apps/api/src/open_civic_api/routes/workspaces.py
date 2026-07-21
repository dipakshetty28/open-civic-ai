from __future__ import annotations

from fastapi import APIRouter, Depends
from open_civic_domain.enums import Role
from open_civic_domain.models import Membership, Workspace
from open_civic_domain.repositories import WorkspaceRepository
from open_civic_domain.schemas import WorkspaceCreate, WorkspaceRead
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..errors import APIError
from ..security import authenticate, get_session

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceRead], operation_id="listWorkspaces")
async def list_workspaces(
    identity: RequestIdentity = Depends(authenticate), session: AsyncSession = Depends(get_session)
) -> list[WorkspaceRead]:
    rows = await WorkspaceRepository(session).list_for_user(identity.user_id)
    return [
        WorkspaceRead.model_validate(workspace).model_copy(update={"role": Role(membership.role)})
        for workspace, membership in rows
    ]


@router.post("", response_model=WorkspaceRead, status_code=201, operation_id="createWorkspace")
async def create_workspace(
    payload: WorkspaceCreate,
    identity: RequestIdentity = Depends(authenticate),
    session: AsyncSession = Depends(get_session),
) -> WorkspaceRead:
    existing = await session.scalar(select(Workspace).where(Workspace.slug == payload.slug))
    if existing:
        raise APIError(409, "Workspace exists", "The workspace slug is already in use")
    workspace = Workspace(name=payload.name, slug=payload.slug)
    session.add(workspace)
    await session.flush()
    session.add(
        Membership(workspace_id=workspace.id, user_id=identity.user_id, role=Role.OWNER.value)
    )
    return WorkspaceRead.model_validate(workspace).model_copy(update={"role": Role.OWNER})

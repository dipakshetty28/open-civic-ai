from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from open_civic_agent_workflows.workflow import ResearchWorkflowEngine
from open_civic_domain.authorization import Permission
from open_civic_domain.models import AuditEvent, ResearchWorkflow
from open_civic_domain.schemas import ResearchWorkflowCreate, ResearchWorkflowRead
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..errors import APIError
from ..security import authorized_source_filter, get_session, require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}/research-workflows", tags=["research"])


@router.post(
    "", response_model=ResearchWorkflowRead, status_code=202, operation_id="createResearchWorkflow"
)
async def create_workflow(
    workspace_id: uuid.UUID,
    payload: ResearchWorkflowCreate,
    request: Request,
    identity: RequestIdentity = Depends(require_permission(Permission.RESEARCH)),
    session: AsyncSession = Depends(get_session),
) -> ResearchWorkflowRead:
    workflow = ResearchWorkflow(
        workspace_id=workspace_id,
        user_id=identity.user_id,
        objective=payload.objective,
        approval_required=payload.require_analysis_approval,
    )
    session.add(workflow)
    await session.flush()
    engine = ResearchWorkflowEngine(request.app.state.settings, request.app.state.services.qa)
    await engine.execute(
        session,
        workflow,
        user_id=identity.user_id,
        source_ids=authorized_source_filter(identity),
    )
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="research.started",
            target_type="research_workflow",
            target_id=str(workflow.id),
            metadata_json={"approval_required": workflow.approval_required},
        )
    )
    return ResearchWorkflowRead.model_validate(workflow)


@router.get("", response_model=list[ResearchWorkflowRead], operation_id="listResearchWorkflows")
async def list_workflows(
    workspace_id: uuid.UUID,
    _: RequestIdentity = Depends(require_permission(Permission.RESEARCH)),
    session: AsyncSession = Depends(get_session),
) -> list[ResearchWorkflowRead]:
    rows = (
        await session.scalars(
            select(ResearchWorkflow)
            .where(ResearchWorkflow.workspace_id == workspace_id)
            .order_by(ResearchWorkflow.created_at.desc())
            .limit(100)
        )
    ).all()
    return [ResearchWorkflowRead.model_validate(row) for row in rows]


@router.post(
    "/{workflow_id}/approve",
    response_model=ResearchWorkflowRead,
    operation_id="approveResearchWorkflow",
)
async def approve(
    workspace_id: uuid.UUID,
    workflow_id: uuid.UUID,
    request: Request,
    identity: RequestIdentity = Depends(require_permission(Permission.RESEARCH)),
    session: AsyncSession = Depends(get_session),
) -> ResearchWorkflowRead:
    workflow = await session.scalar(
        select(ResearchWorkflow).where(
            ResearchWorkflow.id == workflow_id, ResearchWorkflow.workspace_id == workspace_id
        )
    )
    if workflow is None:
        raise APIError(404, "Workflow not found", "No workflow exists in this workspace")
    engine = ResearchWorkflowEngine(request.app.state.settings, request.app.state.services.qa)
    try:
        await engine.approve(workflow)
    except ValueError as exc:
        raise APIError(409, "Approval rejected", str(exc)) from exc
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=identity.user_id,
            action="research.approved",
            target_type="research_workflow",
            target_id=str(workflow.id),
            metadata_json={},
        )
    )
    return ResearchWorkflowRead.model_validate(workflow)

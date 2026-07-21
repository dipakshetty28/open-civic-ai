from __future__ import annotations

import uuid
from typing import cast

from fastapi import APIRouter, Depends, Request
from open_civic_domain.authorization import Permission
from open_civic_domain.schemas import AnswerRead, QuestionRequest
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..security import authorized_source_filter, get_session, require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}/questions", tags=["questions"])


@router.post("", response_model=AnswerRead, operation_id="askQuestion")
async def ask(
    workspace_id: uuid.UUID,
    payload: QuestionRequest,
    request: Request,
    identity: RequestIdentity = Depends(require_permission(Permission.QUESTION)),
    session: AsyncSession = Depends(get_session),
) -> AnswerRead:
    return cast(
        AnswerRead,
        await request.app.state.services.qa.answer(
            session,
            workspace_id=workspace_id,
            user_id=identity.user_id,
            request=payload,
            source_ids=authorized_source_filter(identity),
        ),
    )

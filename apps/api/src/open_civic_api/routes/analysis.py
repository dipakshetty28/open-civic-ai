from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from open_civic_domain.authorization import Permission
from open_civic_domain.schemas import SQLValidationRequest, SQLValidationResult
from open_civic_domain.sql_validation import validate_read_only_sql

from ..context import RequestIdentity
from ..security import require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}/analysis", tags=["analysis"])


@router.post("/validate", response_model=SQLValidationResult, operation_id="validateAnalysisSql")
async def validate_analysis(
    workspace_id: uuid.UUID,
    payload: SQLValidationRequest,
    _: RequestIdentity = Depends(require_permission(Permission.ANALYSIS)),
) -> SQLValidationResult:
    result = validate_read_only_sql(
        payload.sql, allowed_relations=set(payload.allowed_relations), max_rows=payload.max_rows
    )
    return SQLValidationResult(
        valid=result.valid,
        normalized_sql=result.normalized_sql,
        referenced_relations=sorted(result.referenced_relations),
        reasons=result.reasons,
    )

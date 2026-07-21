from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from open_civic_domain.authorization import Permission
from open_civic_domain.schemas import CitationRead, SearchRequest, SearchResult
from open_civic_retrieval.search import RETRIEVAL_VERSION
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import RequestIdentity
from ..security import authorized_source_filter, get_session, require_permission

router = APIRouter(prefix="/workspaces/{workspace_id}/search", tags=["search"])


@router.post("", response_model=SearchResult, operation_id="search")
async def search(
    workspace_id: uuid.UUID,
    payload: SearchRequest,
    request: Request,
    identity: RequestIdentity = Depends(require_permission(Permission.SEARCH)),
    session: AsyncSession = Depends(get_session),
) -> SearchResult:
    hits = await request.app.state.services.search.search(
        session,
        workspace_id=workspace_id,
        query=payload.query,
        dataset_ids=payload.dataset_ids,
        source_ids=authorized_source_filter(identity, payload.source_ids),
        limit=payload.limit,
    )
    results = [
        CitationRead(
            citation_id=hit.citation_id,
            search_document_id=hit.document.id,
            dataset_id=hit.document.dataset_id,
            dataset_version_id=hit.document.dataset_version_id,
            title=hit.document.title,
            source_url=hit.document.source_url,
            excerpt=hit.document.text[:500],
            score=hit.score,
            row_context=hit.document.row_context,
        )
        for hit in hits
    ]
    debug = (
        {"candidate_count": len(hits), "fusion": RETRIEVAL_VERSION}
        if payload.include_debug
        else None
    )
    return SearchResult(
        query=payload.query,
        results=results,
        total=len(results),
        retrieval_version=RETRIEVAL_VERSION,
        debug=debug,
    )

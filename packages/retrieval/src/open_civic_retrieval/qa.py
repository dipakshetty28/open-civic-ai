from __future__ import annotations

import time
import uuid

from open_civic_domain.models import Answer, Citation, QuerySession
from open_civic_domain.schemas import AnswerRead, CitationRead, QuestionRequest
from open_civic_model_gateway.gateway import ModelGateway
from open_civic_model_gateway.types import Evidence
from sqlalchemy.ext.asyncio import AsyncSession

from .citations import resolve_citation, verify_claim_citations
from .search import RETRIEVAL_VERSION, HybridSearchService


class GroundedAnswerService:
    def __init__(self, search: HybridSearchService, gateway: ModelGateway) -> None:
        self.search = search
        self.gateway = gateway

    async def answer(
        self,
        session: AsyncSession,
        *,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        request: QuestionRequest,
        source_ids: list[uuid.UUID] | None = None,
    ) -> AnswerRead:
        started = time.perf_counter()
        hits = await self.search.search(
            session,
            workspace_id=workspace_id,
            query=request.question,
            dataset_ids=request.dataset_ids,
            source_ids=source_ids,
            limit=request.max_evidence,
        )
        evidence = [
            Evidence(
                citation_id=hit.citation_id,
                title=hit.document.title,
                text=hit.document.text[:4000],
                source_url=hit.document.source_url,
            )
            for hit in hits
        ]
        response = await self.gateway.answer(request.question, evidence)
        for claim in response.output.claims:
            if not verify_claim_citations(claim.citation_ids, hits):
                response.output.status = "no_answer"
                response.output.answer = (
                    "The generated claims failed citation verification, so no answer was returned."
                )
                response.output.claims = []
                response.output.confidence = 0.0
                break
        query_session = QuerySession(
            workspace_id=workspace_id,
            user_id=user_id,
            question=request.question,
            classification="answer_from_evidence" if hits else "unsupported",
            retrieval_config={"version": RETRIEVAL_VERSION, "max_evidence": request.max_evidence},
        )
        session.add(query_session)
        await session.flush()
        answer = Answer(
            workspace_id=workspace_id,
            query_session_id=query_session.id,
            text=response.output.answer,
            status=response.output.status,
            confidence=response.output.confidence,
            model_provider=response.provider,
            model_name=response.model,
            prompt_version=response.prompt_version,
            cost_usd=response.usage.cost_usd,
            latency_ms=max(response.usage.latency_ms, int((time.perf_counter() - started) * 1000)),
        )
        session.add(answer)
        await session.flush()
        used_ids = []
        for claim in response.output.claims:
            for citation_id in claim.citation_ids:
                if citation_id not in used_ids:
                    used_ids.append(citation_id)
        citation_reads: list[CitationRead] = []
        for ordinal, citation_id in enumerate(used_ids, start=1):
            hit = resolve_citation(citation_id, hits)
            if hit is None:
                continue
            session.add(
                Citation(
                    workspace_id=workspace_id,
                    answer_id=answer.id,
                    search_document_id=hit.document.id,
                    ordinal=ordinal,
                    claim_text=next(
                        (
                            claim.text
                            for claim in response.output.claims
                            if citation_id in claim.citation_ids
                        ),
                        response.output.answer,
                    ),
                    source_url=hit.document.source_url,
                    context=hit.document.row_context,
                )
            )
            citation_reads.append(
                CitationRead(
                    citation_id=citation_id,
                    search_document_id=hit.document.id,
                    dataset_id=hit.document.dataset_id,
                    dataset_version_id=hit.document.dataset_version_id,
                    title=hit.document.title,
                    source_url=hit.document.source_url,
                    excerpt=hit.document.text[:500],
                    score=hit.score,
                    row_context=hit.document.row_context,
                )
            )
        return AnswerRead(
            answer_id=answer.id,
            status=response.output.status,
            text=response.output.answer,
            confidence=response.output.confidence,
            citations=citation_reads,
            model_provider=response.provider,
            model_name=response.model,
            prompt_version=response.prompt_version,
            cost_usd=response.usage.cost_usd,
            latency_ms=answer.latency_ms,
        )

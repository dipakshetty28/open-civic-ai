from __future__ import annotations

import math
import uuid
from collections import Counter

from open_civic_domain.config import Settings
from open_civic_domain.models import SearchDocument
from open_civic_model_gateway.gateway import ModelGateway
from opensearchpy import OpenSearch
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .citations import RetrievalHit

RETRIEVAL_VERSION = "hybrid-rrf-v1"


def cosine(a: list[float] | None, b: list[float]) -> float:
    if not a or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    an = math.sqrt(sum(x * x for x in a))
    bn = math.sqrt(sum(y * y for y in b))
    return dot / (an * bn) if an and bn else 0.0


def lexical_score(query: str, text: str) -> float:
    q = Counter(query.lower().split())
    d = Counter(text.lower().split())
    if not q:
        return 0.0
    return sum(min(count, d[token]) for token, count in q.items()) / sum(q.values())


class HybridSearchService:
    def __init__(self, settings: Settings, gateway: ModelGateway) -> None:
        self.settings = settings
        self.gateway = gateway
        self._opensearch: OpenSearch | None = None
        if settings.opensearch_url:
            self._opensearch = OpenSearch(
                hosts=[settings.opensearch_url],
                use_ssl=settings.opensearch_url.startswith("https"),
                verify_certs=settings.environment in {"stage", "prod"},
                timeout=10,
                max_retries=2,
                retry_on_timeout=True,
            )

    async def search(
        self,
        session: AsyncSession,
        *,
        workspace_id: uuid.UUID,
        query: str,
        dataset_ids: list[uuid.UUID] | None = None,
        source_ids: list[uuid.UUID] | None = None,
        limit: int = 10,
    ) -> list[RetrievalHit]:
        query_vector = (await self.gateway.embed([query]))[0]
        statement = select(SearchDocument).where(SearchDocument.workspace_id == workspace_id)
        if dataset_ids:
            statement = statement.where(SearchDocument.dataset_id.in_(dataset_ids))
        if source_ids:
            statement = statement.where(SearchDocument.source_id.in_(source_ids))
        documents = list((await session.scalars(statement.limit(5000))).all())
        scored: list[RetrievalHit] = []
        for document in documents:
            lexical = lexical_score(query, f"{document.title} {document.text}")
            semantic = cosine(document.embedding, query_vector)
            # RRF-inspired bounded fusion for local fallback.
            score = 0.55 * lexical + 0.45 * max(0.0, semantic)
            if score > 0:
                scored.append(RetrievalHit(document=document, score=score))
        scored.sort(key=lambda hit: (hit.score, str(hit.document.id)), reverse=True)
        return scored[:limit]

    async def index_documents(self, documents: list[SearchDocument]) -> None:
        if not self._opensearch or not documents:
            return
        index = f"{self.settings.opensearch_index_prefix}-documents-v1"
        if not self._opensearch.indices.exists(index=index):
            self._opensearch.indices.create(
                index=index,
                body={
                    "settings": {"index": {"knn": True}},
                    "mappings": {
                        "properties": {
                            "workspace_id": {"type": "keyword"},
                            "dataset_id": {"type": "keyword"},
                            "source_id": {"type": "keyword"},
                            "title": {"type": "text"},
                            "text": {"type": "text"},
                            "embedding": {
                                "type": "knn_vector",
                                "dimension": self.settings.embedding_dimensions,
                            },
                        }
                    },
                },
            )
        for document in documents:
            self._opensearch.index(
                index=index,
                id=str(document.id),
                body={
                    "workspace_id": str(document.workspace_id),
                    "dataset_id": str(document.dataset_id),
                    "source_id": str(document.source_id),
                    "title": document.title,
                    "text": document.text,
                    "embedding": document.embedding,
                },
                refresh=False,
            )

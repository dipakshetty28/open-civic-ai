from __future__ import annotations

from dataclasses import dataclass

from open_civic_domain.models import SearchDocument


@dataclass(frozen=True)
class RetrievalHit:
    document: SearchDocument
    score: float

    @property
    def citation_id(self) -> str:
        return f"cit_{self.document.id.hex[:16]}"


def verify_claim_citations(claim_ids: list[str], hits: list[RetrievalHit]) -> bool:
    authorized = {hit.citation_id for hit in hits}
    return bool(claim_ids) and all(citation_id in authorized for citation_id in claim_ids)


def resolve_citation(citation_id: str, hits: list[RetrievalHit]) -> RetrievalHit | None:
    return next((hit for hit in hits if hit.citation_id == citation_id), None)

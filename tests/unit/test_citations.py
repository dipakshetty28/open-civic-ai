import uuid

from open_civic_domain.models import SearchDocument
from open_civic_retrieval.citations import RetrievalHit, verify_claim_citations


def test_fake_citation_is_rejected() -> None:
    document = SearchDocument(
        id=uuid.uuid4(),
        workspace_id=uuid.uuid4(),
        dataset_id=uuid.uuid4(),
        dataset_version_id=uuid.uuid4(),
        stable_id="row-1",
        title="Example",
        text="Evidence",
        row_context={},
        metadata_json={},
    )
    hit = RetrievalHit(document=document, score=1.0)
    assert verify_claim_citations([hit.citation_id], [hit])
    assert not verify_claim_citations(["cit_invented"], [hit])

import pytest
from open_civic_model_gateway.gateway import LocalDeterministicGateway
from open_civic_model_gateway.types import Evidence


@pytest.mark.asyncio
async def test_local_answer_has_authorized_citations() -> None:
    gateway = LocalDeterministicGateway(32)
    response = await gateway.answer(
        "What happened?",
        [Evidence(citation_id="cit_1", title="Data", text="The measured value was 42.")],
    )
    assert response.output.status == "answered"
    assert response.output.claims[0].citation_ids == ["cit_1"]

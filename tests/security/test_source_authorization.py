from __future__ import annotations

import uuid

import pytest
from open_civic_api.context import RequestIdentity
from open_civic_api.errors import APIError
from open_civic_api.security import authorized_source_filter, enforce_source_access
from open_civic_domain.schemas import Principal


def identity(allowed: frozenset[uuid.UUID] | None) -> RequestIdentity:
    return RequestIdentity(
        user_id=uuid.uuid4(),
        principal=Principal(subject="test", token_type="development"),
        workspace_id=uuid.uuid4(),
        allowed_source_ids=allowed,
    )


def test_unrestricted_identity_preserves_requested_filter() -> None:
    source_id = uuid.uuid4()
    assert authorized_source_filter(identity(None), [source_id]) == [source_id]


def test_restricted_identity_defaults_to_its_allowlist() -> None:
    source_id = uuid.uuid4()
    assert authorized_source_filter(identity(frozenset({source_id}))) == [source_id]


def test_unauthorized_requested_source_fails_closed() -> None:
    allowed = uuid.uuid4()
    denied = uuid.uuid4()
    with pytest.raises(APIError) as exc_info:
        authorized_source_filter(identity(frozenset({allowed})), [denied])
    assert exc_info.value.status == 403


def test_direct_source_access_fails_closed() -> None:
    with pytest.raises(APIError) as exc_info:
        enforce_source_access(identity(frozenset({uuid.uuid4()})), uuid.uuid4())
    assert exc_info.value.status == 403

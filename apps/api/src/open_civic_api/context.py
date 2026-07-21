from __future__ import annotations

import uuid
from dataclasses import dataclass

from open_civic_domain.authorization import Permission
from open_civic_domain.enums import Role
from open_civic_domain.schemas import Principal


@dataclass(frozen=True)
class RequestIdentity:
    user_id: uuid.UUID
    principal: Principal
    workspace_id: uuid.UUID | None = None
    role: Role | None = None
    permissions: frozenset[Permission] = frozenset()
    allowed_source_ids: frozenset[uuid.UUID] | None = None

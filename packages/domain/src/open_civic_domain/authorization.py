from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .enums import Role


class Permission(StrEnum):
    WORKSPACE_READ = "workspace:read"
    WORKSPACE_MANAGE = "workspace:manage"
    MEMBERS_MANAGE = "members:manage"
    SOURCE_READ = "source:read"
    SOURCE_MANAGE = "source:manage"
    DATASET_READ = "dataset:read"
    DATASET_MANAGE = "dataset:manage"
    SEARCH = "search:execute"
    QUESTION = "question:execute"
    ANALYSIS = "analysis:execute"
    RESEARCH = "research:execute"
    EXPORT = "export:create"
    API_KEY_MANAGE = "api_key:manage"
    AUDIT_READ = "audit:read"
    OPERATIONS_MANAGE = "operations:manage"
    EVALUATION_MANAGE = "evaluation:manage"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    Role.ADMINISTRATOR: frozenset(Permission),
    Role.DATA_MANAGER: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.SOURCE_READ,
            Permission.SOURCE_MANAGE,
            Permission.DATASET_READ,
            Permission.DATASET_MANAGE,
            Permission.SEARCH,
            Permission.QUESTION,
            Permission.ANALYSIS,
            Permission.RESEARCH,
            Permission.EXPORT,
        }
    ),
    Role.ANALYST: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.SOURCE_READ,
            Permission.DATASET_READ,
            Permission.SEARCH,
            Permission.QUESTION,
            Permission.ANALYSIS,
            Permission.RESEARCH,
            Permission.EXPORT,
        }
    ),
    Role.VIEWER: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.SOURCE_READ,
            Permission.DATASET_READ,
            Permission.SEARCH,
            Permission.QUESTION,
        }
    ),
    Role.AUDITOR: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.SOURCE_READ,
            Permission.DATASET_READ,
            Permission.AUDIT_READ,
        }
    ),
}


@dataclass(frozen=True)
class AuthorizationDecision:
    allowed: bool
    reason: str


def authorize(role: Role, permission: Permission) -> AuthorizationDecision:
    if permission in ROLE_PERMISSIONS[role]:
        return AuthorizationDecision(True, "granted")
    return AuthorizationDecision(False, f"role {role.value} lacks {permission.value}")

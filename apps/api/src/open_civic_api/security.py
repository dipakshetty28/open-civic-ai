from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

import httpx
import jwt
from fastapi import Depends, Header, Request
from jwt import PyJWKClient
from open_civic_domain.api_keys import verify_api_key
from open_civic_domain.authorization import ROLE_PERMISSIONS, Permission
from open_civic_domain.config import Settings
from open_civic_domain.enums import Role
from open_civic_domain.models import ApiKey, Membership, User
from open_civic_domain.schemas import Principal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .context import RequestIdentity
from .errors import APIError


@lru_cache(maxsize=8)
def _jwk_client(issuer: str) -> PyJWKClient:
    return PyJWKClient(f"{issuer.rstrip('/')}/.well-known/jwks.json", cache_keys=True)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.database.session() as session:
        yield session


async def _map_user(session: AsyncSession, subject: str, email: str | None) -> User:
    user = await session.scalar(select(User).where(User.subject == subject))
    if user is None:
        user = User(
            subject=subject, email=email or f"{subject}@unknown.invalid", display_name=email
        )
        session.add(user)
        await session.flush()
    elif email and user.email != email:
        user.email = email
    if user.disabled:
        raise APIError(403, "Account disabled", "This identity is disabled")
    return user


async def authenticate(
    request: Request,
    session: AsyncSession = Depends(get_session),
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
) -> RequestIdentity:
    settings: Settings = request.app.state.settings
    if x_api_key:
        prefix = x_api_key[:12]
        record = await session.scalar(select(ApiKey).where(ApiKey.prefix == prefix))
        if record is None or not verify_api_key(x_api_key, record.salt, record.secret_hash):
            raise APIError(401, "Invalid API key", "API key authentication failed")
        now = datetime.now(timezone.utc)
        if record.revoked_at or (record.expires_at and record.expires_at <= now):
            raise APIError(401, "Inactive API key", "API key is revoked or expired")
        record.last_used_at = now
        user = await session.get(User, record.created_by_user_id)
        if user is None:
            raise APIError(401, "Invalid API key", "API key owner no longer exists")
        principal = Principal(
            subject=user.subject, email=user.email, token_type="api_key", scopes=record.scopes
        )
        allowed_source_ids = (
            None
            if record.all_sources
            else frozenset(uuid.UUID(value) for value in record.source_ids)
        )
        return RequestIdentity(
            user_id=user.id,
            principal=principal,
            workspace_id=record.workspace_id,
            allowed_source_ids=allowed_source_ids,
        )

    if not authorization or not authorization.lower().startswith("bearer "):
        raise APIError(401, "Authentication required", "Provide a Bearer token or X-API-Key")
    token = authorization.split(" ", 1)[1]
    if settings.auth_mode == "development":
        if token != settings.dev_token.get_secret_value():
            raise APIError(401, "Invalid token", "Development token is incorrect")
        user = await _map_user(session, settings.dev_subject, settings.dev_email)
        return RequestIdentity(
            user_id=user.id,
            principal=Principal(subject=user.subject, email=user.email, token_type="development"),
        )
    try:
        signing_key = await __import__("asyncio").to_thread(
            _jwk_client(settings.cognito_issuer or "").get_signing_key_from_jwt, token
        )
        unverified = jwt.decode(token, options={"verify_signature": False})
        token_use = unverified.get("token_use")
        if token_use == "id":  # noqa: S105
            claims: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=settings.cognito_audience,
                issuer=settings.cognito_issuer,
                options={"require": ["exp", "iss", "sub", "token_use"]},
            )
        elif token_use == "access":  # noqa: S105
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=settings.cognito_issuer,
                options={
                    "verify_aud": False,
                    "require": ["exp", "iss", "sub", "token_use", "client_id"],
                },
            )
            if claims.get("client_id") != settings.cognito_audience:
                raise APIError(401, "Invalid token", "OIDC client_id validation failed")
        else:
            raise APIError(401, "Invalid token", "Unsupported token_use")
    except (jwt.PyJWTError, httpx.HTTPError, ValueError) as exc:
        raise APIError(401, "Invalid token", "OIDC token validation failed") from exc
    user = await _map_user(session, str(claims["sub"]), claims.get("email"))
    return RequestIdentity(
        user_id=user.id,
        principal=Principal(subject=user.subject, email=user.email, token_type="oidc"),
    )


async def workspace_identity(
    workspace_id: uuid.UUID,
    identity: RequestIdentity = Depends(authenticate),
    session: AsyncSession = Depends(get_session),
) -> RequestIdentity:
    if identity.workspace_id is not None and identity.workspace_id != workspace_id:
        raise APIError(403, "Workspace denied", "API key is not scoped to this workspace")
    membership = await session.scalar(
        select(Membership).where(
            Membership.workspace_id == workspace_id, Membership.user_id == identity.user_id
        )
    )
    if membership is None:
        raise APIError(403, "Workspace denied", "No active workspace membership")
    role = Role(membership.role)
    membership_sources = (
        None
        if membership.all_sources
        else frozenset(uuid.UUID(value) for value in membership.source_ids)
    )
    if identity.allowed_source_ids is None:
        allowed_source_ids = membership_sources
    elif membership_sources is None:
        allowed_source_ids = identity.allowed_source_ids
    else:
        allowed_source_ids = identity.allowed_source_ids & membership_sources
    return RequestIdentity(
        user_id=identity.user_id,
        principal=identity.principal,
        workspace_id=workspace_id,
        role=role,
        permissions=ROLE_PERMISSIONS[role],
        allowed_source_ids=allowed_source_ids,
    )


def enforce_source_access(identity: RequestIdentity, source_id: uuid.UUID) -> None:
    if identity.allowed_source_ids is not None and source_id not in identity.allowed_source_ids:
        raise APIError(403, "Source denied", "This identity cannot access the requested source")


def authorized_source_filter(
    identity: RequestIdentity, requested: list[uuid.UUID] | None = None
) -> list[uuid.UUID] | None:
    requested_set = set(requested or [])
    if identity.allowed_source_ids is None:
        return list(requested_set) if requested_set else None
    unauthorized = requested_set - identity.allowed_source_ids
    if unauthorized:
        raise APIError(403, "Source denied", "One or more requested sources are not authorized")
    return list(requested_set or identity.allowed_source_ids)


def require_permission(
    permission: Permission,
) -> Callable[..., Awaitable[RequestIdentity]]:
    async def dependency(
        identity: RequestIdentity = Depends(workspace_identity),
    ) -> RequestIdentity:
        if permission not in identity.permissions:
            raise APIError(403, "Permission denied", f"Missing permission: {permission.value}")
        return identity

    return dependency

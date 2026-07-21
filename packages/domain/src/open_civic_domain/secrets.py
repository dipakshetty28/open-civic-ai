from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Protocol, cast

import aioboto3

from .config import Settings


class SecretResolutionError(RuntimeError):
    """Raised when a configured source credential cannot be resolved safely."""


class SecretResolver(Protocol):
    async def resolve(self, reference: str | None) -> dict[str, Any]: ...


class EmptySecretResolver:
    async def resolve(self, reference: str | None) -> dict[str, Any]:
        if reference:
            raise SecretResolutionError("source secret resolver is not configured")
        return {}


class LocalSecretResolver:
    """Development-only secret resolver.

    References are either ``env:VARIABLE`` or JSON files below the configured root.
    Absolute paths and traversal are rejected.
    """

    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    async def resolve(self, reference: str | None) -> dict[str, Any]:
        if not reference:
            return {}
        if reference.startswith("env:"):
            variable = reference.removeprefix("env:")
            if not variable or not variable.replace("_", "").isalnum():
                raise SecretResolutionError("invalid environment secret reference")
            raw = os.environ.get(variable)
            if raw is None:
                raise SecretResolutionError(
                    f"secret environment variable is unavailable: {variable}"
                )
            return _decode_secret(raw)
        relative = Path(reference)
        if relative.is_absolute():
            raise SecretResolutionError("absolute local secret paths are forbidden")
        path = (self.root / relative).resolve()
        if self.root not in path.parents:
            raise SecretResolutionError("local secret reference escapes configured root")
        try:
            return _decode_secret(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise SecretResolutionError("local secret reference does not exist") from exc


class AwsSecretsManagerResolver:
    def __init__(self, settings: Settings) -> None:
        self.session = aioboto3.Session(region_name=settings.secrets_region)
        self.endpoint_url = settings.secrets_endpoint_url

    async def resolve(self, reference: str | None) -> dict[str, Any]:
        if not reference:
            return {}
        async with self.session.client("secretsmanager", endpoint_url=self.endpoint_url) as client:
            response = await client.get_secret_value(SecretId=reference)
        raw = response.get("SecretString")
        if not isinstance(raw, str):
            raise SecretResolutionError("binary source secrets are not supported")
        return _decode_secret(raw)


def _decode_secret(raw: str) -> dict[str, Any]:
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SecretResolutionError("source secret must be a JSON object") from exc
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise SecretResolutionError("source secret must be a JSON object")
    return cast(dict[str, Any], value)


def build_secret_resolver(settings: Settings) -> SecretResolver:
    if settings.secret_backend == "secretsmanager":
        return AwsSecretsManagerResolver(settings)
    return LocalSecretResolver(settings.local_secret_dir)

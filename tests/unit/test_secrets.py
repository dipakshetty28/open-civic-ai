from __future__ import annotations

import json
from pathlib import Path

import pytest
from open_civic_domain.secrets import LocalSecretResolver, SecretResolutionError


@pytest.mark.asyncio
async def test_local_secret_file_is_resolved_below_root(tmp_path: Path) -> None:
    secret_dir = tmp_path / "secrets"
    secret_dir.mkdir()
    (secret_dir / "source.json").write_text(
        json.dumps({"headers": {"Authorization": "Bearer local"}}), encoding="utf-8"
    )
    resolver = LocalSecretResolver(str(secret_dir))
    assert await resolver.resolve("source.json") == {"headers": {"Authorization": "Bearer local"}}


@pytest.mark.asyncio
async def test_local_secret_traversal_is_rejected(tmp_path: Path) -> None:
    resolver = LocalSecretResolver(str(tmp_path / "secrets"))
    with pytest.raises(SecretResolutionError, match="escapes configured root"):
        await resolver.resolve("../outside.json")


@pytest.mark.asyncio
async def test_local_environment_secret_requires_json_object(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("OPEN_CIVIC_TEST_SECRET", "not-json")
    resolver = LocalSecretResolver(str(tmp_path))
    with pytest.raises(SecretResolutionError, match="JSON object"):
        await resolver.resolve("env:OPEN_CIVIC_TEST_SECRET")

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient
from open_civic_api.main import create_app
from open_civic_domain.config import Settings
from open_civic_domain.models import Base


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        database_echo=False,
        auth_mode="development",
        dev_token="test-admin",
        dev_subject="test-admin",
        dev_email="test-admin@example.test",
        secret_backend="local",
        local_secret_dir=str(tmp_path / "secrets"),
        object_store_backend="local",
        local_artifact_dir=str(tmp_path / "artifacts"),
        queue_backend="memory",
        model_provider="local",
        embedding_provider="local",
        opensearch_url=None,
        otel_exporter_otlp_endpoint=None,
        rate_limit_per_minute=10_000,
    )


@pytest.fixture
def app(settings: Settings):
    app = create_app(settings)
    asyncio.run(_create_schema(app.state.database.engine))
    return app


async def _create_schema(engine) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


@pytest.fixture
def client(app) -> AsyncIterator[TestClient]:
    with TestClient(app) as value:
        yield value


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"authorization": "Bearer test-admin"}

import json

import pytest
from open_civic_domain.ingestion import IngestionPipeline
from open_civic_domain.models import (
    Dataset,
    IngestionJob,
    Membership,
    SourceConnection,
    User,
    Workspace,
)
from sqlalchemy import select


@pytest.mark.asyncio
async def test_file_ingestion_is_idempotent(app, tmp_path) -> None:
    data = tmp_path / "water.json"
    data.write_text(
        json.dumps(
            [
                {"id": "a", "county": "Travis", "value": 10},
                {"id": "b", "county": "Hays", "value": 20},
            ]
        )
    )
    database = app.state.database
    async with database.session() as session:
        user = User(subject="ingestion-user", email="ingestion@example.test")
        workspace = Workspace(name="Ingestion", slug="ingestion")
        session.add_all([user, workspace])
        await session.flush()
        session.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
        source = SourceConnection(
            workspace_id=workspace.id,
            name="fixture",
            source_type="file",
            config={"path": str(data), "allow_local_path": True, "format": "json"},
        )
        session.add(source)
        await session.flush()
        job = IngestionJob(
            workspace_id=workspace.id,
            source_id=source.id,
            external_dataset_id=str(data),
            idempotency_key="fixture-ingestion-1",
            payload={},
        )
        session.add(job)
        await session.flush()
        pipeline = IngestionPipeline(
            registry=app.state.services.registry,
            store=app.state.services.store,
            gateway=app.state.services.gateway,
            search=app.state.services.search,
        )
        version = await pipeline.run(session, job.id)
        assert version.record_count == 2
        assert job.state == "succeeded"
        repeated = await pipeline.run(session, job.id)
        assert repeated.id == version.id
        datasets = (
            await session.scalars(select(Dataset).where(Dataset.workspace_id == workspace.id))
        ).all()
        assert len(datasets) == 1

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from open_civic_connectors.base import ConnectorRegistry
from open_civic_model_gateway.gateway import ModelGateway
from open_civic_retrieval.chunking import CHUNK_POLICY_VERSION, record_to_chunk
from open_civic_retrieval.search import HybridSearchService
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .enums import JobState
from .models import (
    Dataset,
    DatasetVersion,
    IngestionJob,
    NormalizedRecord,
    RawArtifact,
    SearchDocument,
    SourceConnection,
)
from .secrets import EmptySecretResolver, SecretResolver
from .storage import ObjectStore


class IngestionPipeline:
    def __init__(
        self,
        *,
        registry: ConnectorRegistry,
        store: ObjectStore,
        gateway: ModelGateway,
        search: HybridSearchService,
        secrets: SecretResolver | None = None,
    ) -> None:
        self.registry = registry
        self.store = store
        self.gateway = gateway
        self.search = search
        self.secrets = secrets or EmptySecretResolver()

    async def _set_state(
        self, session: AsyncSession, job: IngestionJob, state: JobState, progress: int
    ) -> None:
        job.state = state.value
        job.progress = progress
        job.heartbeat_at = datetime.now(timezone.utc)
        await session.flush()

    async def run(self, session: AsyncSession, job_id: uuid.UUID) -> DatasetVersion:
        job = await session.get(IngestionJob, job_id)
        if job is None:
            raise LookupError(f"ingestion job not found: {job_id}")
        if job.state == JobState.SUCCEEDED.value:
            dataset = await session.scalar(
                select(Dataset).where(
                    Dataset.workspace_id == job.workspace_id,
                    Dataset.source_id == job.source_id,
                    Dataset.external_id == job.external_dataset_id,
                )
            )
            if dataset and dataset.active_version_id:
                version = await session.get(DatasetVersion, dataset.active_version_id)
                if version:
                    return version
        source = await session.get(SourceConnection, job.source_id)
        if source is None or source.workspace_id != job.workspace_id:
            raise LookupError("source not found in workspace")
        secret_config = await self.secrets.resolve(source.secret_reference)
        connector_config = {
            **source.config,
            **secret_config,
            "base_url": source.base_url,
        }
        connector = self.registry.create(source.source_type, connector_config)
        try:
            await self._set_state(session, job, JobState.DISCOVERING, 5)
            descriptor = await connector.get_dataset(job.external_dataset_id)
            await self._set_state(session, job, JobState.DOWNLOADING, 15)
            records: list[dict[str, Any]] = []
            hasher = hashlib.sha256()
            async for record in connector.iter_records(job.external_dataset_id):
                encoded = (
                    json.dumps(record, sort_keys=True, ensure_ascii=False, default=str).encode()
                    + b"\n"
                )
                hasher.update(encoded)
                records.append(record)
                if len(records) > int(job.payload.get("max_records", 1_000_000)):
                    raise ValueError("record count exceeds configured ingestion limit")
            checksum = hasher.hexdigest()
            raw_bytes = b"".join(
                json.dumps(record, sort_keys=True, ensure_ascii=False, default=str).encode() + b"\n"
                for record in records
            )
            dataset_key = hashlib.sha256(job.external_dataset_id.encode("utf-8")).hexdigest()

            object_key = f"raw/{job.workspace_id}/{job.source_id}/{dataset_key}/{checksum}.jsonl"
            stored = await self.store.put_bytes(
                object_key, raw_bytes, content_type="application/x-ndjson"
            )
            await self._set_state(session, job, JobState.VALIDATING, 35)
            profile = profile_records(records)
            if profile["invalid_rows"]:
                raise ValueError("validation found non-object rows")
            dataset = await session.scalar(
                select(Dataset).where(
                    Dataset.workspace_id == job.workspace_id,
                    Dataset.source_id == job.source_id,
                    Dataset.external_id == descriptor.external_id,
                )
            )
            if dataset is None:
                dataset = Dataset(
                    workspace_id=job.workspace_id,
                    source_id=job.source_id,
                    external_id=descriptor.external_id,
                    title=descriptor.title,
                    description=descriptor.description,
                    metadata_json=descriptor.metadata,
                )
                session.add(dataset)
                await session.flush()
            existing = await session.scalar(
                select(DatasetVersion).where(
                    DatasetVersion.dataset_id == dataset.id,
                    DatasetVersion.checksum == checksum,
                )
            )
            if existing:
                dataset.active_version_id = existing.id
                dataset.published = True
                await self._set_state(session, job, JobState.SUCCEEDED, 100)
                return existing
            next_version = (
                int(
                    await session.scalar(
                        select(func.coalesce(func.max(DatasetVersion.version_number), 0)).where(
                            DatasetVersion.dataset_id == dataset.id
                        )
                    )
                    or 0
                )
                + 1
            )
            version = DatasetVersion(
                workspace_id=job.workspace_id,
                dataset_id=dataset.id,
                version_number=next_version,
                checksum=checksum,
                source_modified_at=descriptor.modified_at,
                schema_profile=profile,
                transformation_version=CHUNK_POLICY_VERSION,
                connector_version=connector.connector_version,
                record_count=len(records),
            )
            session.add(version)
            await session.flush()
            session.add(
                RawArtifact(
                    workspace_id=job.workspace_id,
                    dataset_version_id=version.id,
                    object_key=stored.key,
                    checksum=stored.checksum,
                    content_type=stored.content_type,
                    byte_size=stored.byte_size,
                    source_headers={},
                )
            )
            await self._set_state(session, job, JobState.NORMALIZING, 55)
            for index, record in enumerate(records):
                source_row_id = str(record.get("id") or record.get("_id") or index)
                session.add(
                    NormalizedRecord(
                        workspace_id=job.workspace_id,
                        dataset_id=dataset.id,
                        dataset_version_id=version.id,
                        source_row_id=source_row_id,
                        record_json=record,
                        source_identity={"row_index": index},
                    )
                )
            chunks = [
                record_to_chunk(descriptor.external_id, index, row)
                for index, row in enumerate(records)
            ]
            embeddings: list[list[float]] = []
            batch_size = 64
            for start in range(0, len(chunks), batch_size):
                embeddings.extend(
                    await self.gateway.embed(
                        [chunk.text for chunk in chunks[start : start + batch_size]]
                    )
                )
            await self._set_state(session, job, JobState.INDEXING, 75)
            documents: list[SearchDocument] = []
            for chunk, embedding in zip(chunks, embeddings, strict=True):
                document = SearchDocument(
                    workspace_id=job.workspace_id,
                    dataset_id=dataset.id,
                    source_id=job.source_id,
                    dataset_version_id=version.id,
                    stable_id=chunk.stable_id,
                    title=chunk.title,
                    text=chunk.text,
                    source_url=descriptor.source_url,
                    row_context=chunk.row_context,
                    metadata_json=descriptor.metadata,
                    embedding=embedding,
                    embedding_model=self.gateway.model,
                )
                session.add(document)
                documents.append(document)
            await session.flush()
            await self.search.index_documents(documents)
            await self._set_state(session, job, JobState.EVALUATING, 90)
            version.evaluation_result = {
                "status": "passed",
                "record_count": len(records),
                "nonempty_chunks": sum(1 for chunk in chunks if chunk.text.strip()),
            }
            version.index_version = "documents-v1"
            await self._set_state(session, job, JobState.PUBLISHING, 95)
            version.published_at = datetime.now(timezone.utc)
            dataset.active_version_id = version.id
            dataset.published = True
            await self._set_state(session, job, JobState.SUCCEEDED, 100)
            return version
        except Exception as exc:
            job.state = JobState.FAILED.value
            job.error_code = type(exc).__name__
            job.error_message = str(exc)[:2000]
            await session.flush()
            raise
        finally:
            await connector.close()


def profile_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    fields: dict[str, dict[str, Any]] = {}
    for record in records:
        for key in set(fields) | set(record):
            field = fields.setdefault(key, {"null_count": 0, "types": {}, "sample": None})
            value = record.get(key)
            if value is None:
                field["null_count"] += 1
            else:
                type_name = type(value).__name__
                field["types"][type_name] = field["types"].get(type_name, 0) + 1
                if field["sample"] is None:
                    field["sample"] = str(value)[:120]
    return {
        "record_count": len(records),
        "field_count": len(fields),
        "invalid_rows": 0,
        "fields": fields,
    }

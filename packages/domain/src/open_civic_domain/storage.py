from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol, cast

import aioboto3

from .config import Settings


@dataclass(frozen=True)
class StoredObject:
    key: str
    checksum: str
    byte_size: int
    content_type: str


class ObjectStore(Protocol):
    async def put_bytes(
        self,
        key: str,
        data: bytes,
        *,
        content_type: str,
    ) -> StoredObject: ...

    async def get_bytes(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...


class LocalObjectStore:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        """
        Map the logical object key to a short deterministic local path.

        S3 supports long hierarchical keys, but writing those keys literally to
        disk can exceed Windows path limits. The logical key remains unchanged in
        StoredObject; only its local physical representation is hashed.
        """
        normalized = key.replace("\\", "/")
        logical_path = PurePosixPath(normalized)

        parts = [part for part in logical_path.parts if part not in {"", "."}]

        if not parts or ".." in parts or logical_path.is_absolute():
            raise ValueError("invalid object key")

        normalized = "/".join(parts)
        digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()

        path = (self.root / digest[:2] / digest[2:4] / digest).resolve()

        if self.root not in path.parents:
            raise ValueError("object key escapes storage root")

        return path

    async def put_bytes(
        self,
        key: str,
        data: bytes,
        *,
        content_type: str,
    ) -> StoredObject:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)

        if path.exists():
            existing = path.read_bytes()

            if existing != data:
                raise FileExistsError(
                    f"immutable object already exists with different content: {key}"
                )
        else:
            path.write_bytes(data)

        checksum = hashlib.sha256(data).hexdigest()

        return StoredObject(
            key=key,
            checksum=checksum,
            byte_size=len(data),
            content_type=content_type,
        )

    async def get_bytes(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    async def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


class S3ObjectStore:
    def __init__(self, settings: Settings) -> None:
        self.bucket = settings.s3_bucket
        self.session = aioboto3.Session(
            region_name=settings.s3_region,
        )
        self.endpoint_url = settings.s3_endpoint_url

    async def put_bytes(
        self,
        key: str,
        data: bytes,
        *,
        content_type: str,
    ) -> StoredObject:
        checksum = hashlib.sha256(data).hexdigest()

        async with self.session.client(
            "s3",
            endpoint_url=self.endpoint_url,
        ) as client:
            await client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                Metadata={"sha256": checksum},
                ServerSideEncryption="AES256",
            )

        return StoredObject(
            key=key,
            checksum=checksum,
            byte_size=len(data),
            content_type=content_type,
        )

    async def get_bytes(self, key: str) -> bytes:
        async with self.session.client(
            "s3",
            endpoint_url=self.endpoint_url,
        ) as client:
            response = await client.get_object(
                Bucket=self.bucket,
                Key=key,
            )

            return cast(bytes, await response["Body"].read())

    async def delete(self, key: str) -> None:
        async with self.session.client(
            "s3",
            endpoint_url=self.endpoint_url,
        ) as client:
            await client.delete_object(
                Bucket=self.bucket,
                Key=key,
            )


def build_object_store(settings: Settings) -> ObjectStore:
    if settings.object_store_backend == "s3":
        return S3ObjectStore(settings)

    return LocalObjectStore(settings.local_artifact_dir)

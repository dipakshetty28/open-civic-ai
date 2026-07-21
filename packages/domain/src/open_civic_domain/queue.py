from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Protocol

import aioboto3

from .config import Settings


@dataclass(frozen=True)
class QueueMessage:
    message_id: str
    receipt_handle: str
    body: dict[str, Any]
    receive_count: int = 1


class QueueClient(Protocol):
    async def send(self, body: dict[str, Any], *, deduplication_key: str) -> str: ...
    async def receive(self, *, wait_seconds: int = 10) -> QueueMessage | None: ...
    async def delete(self, receipt_handle: str) -> None: ...
    async def change_visibility(self, receipt_handle: str, timeout_seconds: int) -> None: ...


class MemoryQueue:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[QueueMessage] = asyncio.Queue()
        self._counter = 0

    async def send(self, body: dict[str, Any], *, deduplication_key: str) -> str:
        self._counter += 1
        message_id = f"memory-{self._counter}"
        await self._queue.put(QueueMessage(message_id, message_id, body))
        return message_id

    async def receive(self, *, wait_seconds: int = 10) -> QueueMessage | None:
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=wait_seconds)
        except TimeoutError:
            return None

    async def delete(self, receipt_handle: str) -> None:
        return None

    async def change_visibility(self, receipt_handle: str, timeout_seconds: int) -> None:
        return None


class SQSQueue:
    def __init__(self, settings: Settings) -> None:
        if not settings.sqs_queue_url:
            raise ValueError("SQS queue URL is required")
        self.queue_url = settings.sqs_queue_url
        self.session = aioboto3.Session(region_name=settings.s3_region)
        self.endpoint_url = settings.sqs_endpoint_url

    async def send(self, body: dict[str, Any], *, deduplication_key: str) -> str:
        async with self.session.client("sqs", endpoint_url=self.endpoint_url) as client:
            kwargs: dict[str, Any] = {
                "QueueUrl": self.queue_url,
                "MessageBody": json.dumps(body, separators=(",", ":"), sort_keys=True),
                "MessageAttributes": {
                    "schema_version": {
                        "DataType": "Number",
                        "StringValue": str(body.get("schema_version", 1)),
                    }
                },
            }
            if self.queue_url.endswith(".fifo"):
                kwargs["MessageGroupId"] = str(body.get("workspace_id", "global"))
                kwargs["MessageDeduplicationId"] = deduplication_key
            response = await client.send_message(**kwargs)
            return str(response["MessageId"])

    async def receive(self, *, wait_seconds: int = 10) -> QueueMessage | None:
        async with self.session.client("sqs", endpoint_url=self.endpoint_url) as client:
            response = await client.receive_message(
                QueueUrl=self.queue_url,
                MaxNumberOfMessages=1,
                WaitTimeSeconds=min(wait_seconds, 20),
                AttributeNames=["ApproximateReceiveCount"],
            )
        messages = response.get("Messages", [])
        if not messages:
            return None
        item = messages[0]
        return QueueMessage(
            message_id=str(item["MessageId"]),
            receipt_handle=str(item["ReceiptHandle"]),
            body=json.loads(item["Body"]),
            receive_count=int(item.get("Attributes", {}).get("ApproximateReceiveCount", "1")),
        )

    async def delete(self, receipt_handle: str) -> None:
        async with self.session.client("sqs", endpoint_url=self.endpoint_url) as client:
            await client.delete_message(QueueUrl=self.queue_url, ReceiptHandle=receipt_handle)

    async def change_visibility(self, receipt_handle: str, timeout_seconds: int) -> None:
        async with self.session.client("sqs", endpoint_url=self.endpoint_url) as client:
            await client.change_message_visibility(
                QueueUrl=self.queue_url,
                ReceiptHandle=receipt_handle,
                VisibilityTimeout=timeout_seconds,
            )


def build_queue(settings: Settings) -> QueueClient:
    return SQSQueue(settings) if settings.queue_backend == "sqs" else MemoryQueue()

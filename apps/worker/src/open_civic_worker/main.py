from __future__ import annotations

import asyncio
import signal
import uuid

from open_civic_connectors.registry import build_registry
from open_civic_domain.config import get_settings
from open_civic_domain.database import Database
from open_civic_domain.ingestion import IngestionPipeline
from open_civic_domain.queue import build_queue
from open_civic_domain.secrets import build_secret_resolver
from open_civic_domain.storage import build_object_store
from open_civic_model_gateway.gateway import build_model_gateway
from open_civic_observability import configure_logging, get_logger
from open_civic_retrieval.search import HybridSearchService

logger = get_logger("worker")


class Worker:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.database = Database(self.settings)
        self.queue = build_queue(self.settings)
        gateway = build_model_gateway(self.settings)
        search = HybridSearchService(self.settings, gateway)
        self.pipeline = IngestionPipeline(
            registry=build_registry(),
            store=build_object_store(self.settings),
            gateway=gateway,
            search=search,
            secrets=build_secret_resolver(self.settings),
        )
        self.stopping = asyncio.Event()

    async def run(self) -> None:
        logger.info("worker.started")
        while not self.stopping.is_set():
            message = await self.queue.receive(wait_seconds=10)
            if message is None:
                continue
            try:
                if message.body.get("event_type") != "ingestion.requested":
                    logger.warning("worker.unknown_message", message_id=message.message_id)
                    await self.queue.delete(message.receipt_handle)
                    continue
                job_id = uuid.UUID(message.body["job_id"])
                async with self.database.session() as session:
                    await self.pipeline.run(session, job_id)
                await self.queue.delete(message.receipt_handle)
                logger.info("worker.job_succeeded", job_id=str(job_id))
            except Exception:
                logger.exception(
                    "worker.job_failed",
                    message_id=message.message_id,
                    receive_count=message.receive_count,
                )
                if message.receive_count < 5:
                    await self.queue.change_visibility(
                        message.receipt_handle, min(900, 30 * (2**message.receive_count))
                    )
                else:
                    # SQS redrive policy moves this to the DLQ after max receives.
                    await asyncio.sleep(1)
        await self.database.close()
        logger.info("worker.stopped")


def run() -> None:
    configure_logging(get_settings().log_level, json_logs=get_settings().environment != "local")
    worker = Worker()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, worker.stopping.set)
        except NotImplementedError:
            pass
    loop.run_until_complete(worker.run())


if __name__ == "__main__":
    run()

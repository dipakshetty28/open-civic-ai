from __future__ import annotations

from dataclasses import dataclass

from open_civic_connectors.base import ConnectorRegistry
from open_civic_domain.config import Settings
from open_civic_domain.queue import QueueClient
from open_civic_domain.secrets import SecretResolver
from open_civic_domain.storage import ObjectStore
from open_civic_model_gateway.gateway import ModelGateway
from open_civic_retrieval.qa import GroundedAnswerService
from open_civic_retrieval.search import HybridSearchService


@dataclass
class Services:
    settings: Settings
    registry: ConnectorRegistry
    store: ObjectStore
    queue: QueueClient
    secrets: SecretResolver
    gateway: ModelGateway
    search: HybridSearchService
    qa: GroundedAnswerService

from __future__ import annotations

from .arcgis import ArcGISConnector
from .base import ConnectorRegistry
from .ckan import CKANConnector
from .files import FileConnector
from .generic_rest import GenericRESTConnector
from .socrata import SocrataConnector


def build_registry() -> ConnectorRegistry:
    registry = ConnectorRegistry()
    registry.register("ckan", lambda config: CKANConnector(config))
    registry.register("socrata", lambda config: SocrataConnector(config))
    registry.register("arcgis", lambda config: ArcGISConnector(config))
    registry.register("file", lambda config: FileConnector(config))
    registry.register("generic_rest", lambda config: GenericRESTConnector(config))
    return registry

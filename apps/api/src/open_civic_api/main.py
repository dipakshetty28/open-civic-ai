from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from open_civic_connectors.registry import build_registry
from open_civic_domain.config import Settings, get_settings
from open_civic_domain.database import Database
from open_civic_domain.queue import build_queue
from open_civic_domain.secrets import build_secret_resolver
from open_civic_domain.storage import build_object_store
from open_civic_model_gateway.gateway import build_model_gateway
from open_civic_observability import configure_logging, configure_telemetry
from open_civic_retrieval.qa import GroundedAnswerService
from open_civic_retrieval.search import HybridSearchService

from .errors import install_error_handlers
from .middleware import BodyLimitMiddleware, CorrelationMiddleware, InMemoryRateLimitMiddleware
from .routes import router
from .services import Services


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    configure_logging(resolved.log_level, json_logs=resolved.environment != "local")
    database = Database(resolved)
    gateway = build_model_gateway(resolved)
    search = HybridSearchService(resolved, gateway)
    qa = GroundedAnswerService(search, gateway)
    services = Services(
        settings=resolved,
        registry=build_registry(),
        store=build_object_store(resolved),
        queue=build_queue(resolved),
        secrets=build_secret_resolver(resolved),
        gateway=gateway,
        search=search,
        qa=qa,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = resolved
        app.state.database = database
        app.state.services = services
        yield
        await database.close()

    app = FastAPI(
        title="OpenCivic AI API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs" if resolved.environment != "prod" else None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = resolved
    app.state.database = database
    app.state.services = services
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "authorization",
            "content-type",
            "x-api-key",
            "x-correlation-id",
            "idempotency-key",
        ],
    )
    app.add_middleware(InMemoryRateLimitMiddleware, limit_per_minute=resolved.rate_limit_per_minute)
    app.add_middleware(BodyLimitMiddleware, limit=resolved.request_body_limit_bytes)
    app.add_middleware(CorrelationMiddleware)
    app.include_router(router)
    install_error_handlers(app)
    configure_telemetry(
        service_name="open-civic-api",
        endpoint=resolved.otel_exporter_otlp_endpoint,
        app=app,
        engine=database.engine.sync_engine,
    )
    return app


def run() -> None:
    settings = get_settings()

    uvicorn.run(
        create_app(settings),
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
        proxy_headers=True,
    )

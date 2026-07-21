from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/health", operation_id="health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "open-civic-api"}


@router.get("/ready", operation_id="readiness")
async def readiness(request: Request) -> dict[str, str]:
    await request.app.state.database.ping()
    return {"status": "ready"}

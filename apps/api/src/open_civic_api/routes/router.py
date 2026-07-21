from fastapi import APIRouter

from . import (
    administration,
    analysis,
    api_keys,
    datasets,
    health,
    ingestion,
    questions,
    search,
    sources,
    workflows,
    workspaces,
)

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(workspaces.router)
router.include_router(sources.router)
router.include_router(datasets.router)
router.include_router(ingestion.router)
router.include_router(search.router)
router.include_router(questions.router)
router.include_router(analysis.router)
router.include_router(workflows.router)
router.include_router(api_keys.router)
router.include_router(administration.router)

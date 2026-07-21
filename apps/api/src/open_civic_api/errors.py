from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class APIError(Exception):
    def __init__(
        self, status: int, title: str, detail: str, *, error_type: str = "about:blank"
    ) -> None:
        self.status = status
        self.title = title
        self.detail = detail
        self.error_type = error_type


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIError)
    async def api_error(request: Request, exc: APIError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content={
                "type": exc.error_type,
                "title": exc.title,
                "status": exc.status,
                "detail": exc.detail,
                "instance": str(request.url.path),
                "correlation_id": getattr(request.state, "correlation_id", None),
            },
            media_type="application/problem+json",
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "type": "https://open-civic-ai.local/problems/validation",
                "title": "Request validation failed",
                "status": 422,
                "detail": "One or more fields are invalid.",
                "instance": str(request.url.path),
                "correlation_id": getattr(request.state, "correlation_id", None),
                "errors": exc.errors(),
            },
            media_type="application/problem+json",
        )

# syntax=docker/dockerfile:1.7

FROM python:3.13.5-slim-bookworm AS build

COPY --from=ghcr.io/astral-sh/uv:0.10.0 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
COPY apps apps
COPY packages packages

RUN uv sync --frozen --no-dev --no-editable

FROM python:3.13.5-slim-bookworm AS runtime

ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd \
        --system \
        --uid 10001 \
        --gid app \
        --home-dir /app \
        app

COPY --from=build --chown=app:app /app/.venv /app/.venv

USER 10001:10001

ENTRYPOINT ["open-civic-worker"]
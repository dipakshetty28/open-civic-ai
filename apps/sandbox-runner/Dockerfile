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

RUN groupadd --system --gid 10002 sandbox \
    && useradd \
        --system \
        --uid 10002 \
        --gid sandbox \
        --home-dir /app \
        sandbox \
    && mkdir /input /output \
    && chown -R sandbox:sandbox /input /output

COPY --from=build --chown=sandbox:sandbox /app/.venv /app/.venv

USER 10002:10002

ENTRYPOINT ["open-civic-sandbox"]
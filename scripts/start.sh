#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose config >/dev/null
docker compose up -d postgres redis opensearch localstack otel-collector
docker compose run --rm migrate
docker compose up -d api worker web
docker compose ps

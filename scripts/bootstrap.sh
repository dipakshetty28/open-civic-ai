#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v uv >/dev/null || { echo 'ERROR: uv is required.' >&2; exit 1; }
command -v node >/dev/null || { echo 'ERROR: Node.js 22 is required.' >&2; exit 1; }
[[ -f .env ]] || cp .env.example .env

if grep -q 'packages.applied-caas-gateway1.internal.api.openai.org' uv.lock; then
  echo 'ERROR: uv.lock contains a private build-environment package registry.' >&2
  echo 'Run scripts/repair-python-lock.sh, then rerun scripts/bootstrap.sh.' >&2
  exit 1
fi

uv sync --extra dev --frozen
corepack enable
pnpm install --frozen-lockfile
uv run python scripts/generate_openapi.py
pnpm --filter @open-civic/web contracts:generate
echo 'Bootstrap complete. Review .env before starting services.'

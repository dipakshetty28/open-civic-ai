#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv sync --extra dev --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy apps packages
uv run pytest -q
uv run python scripts/run_evaluations.py --suite release --offline
uv run python scripts/generate_openapi.py
corepack enable
pnpm install --frozen-lockfile
pnpm --filter @open-civic/web contracts:generate
pnpm lint
pnpm typecheck
pnpm test
pnpm build
uv run python scripts/validate_compose.py
uv run python scripts/check_terraform_syntax.py
uv run python scripts/check_terraform_security.py
uv run python scripts/validate_workflows.py
uv run python scripts/check_release_readiness.py
if command -v docker >/dev/null; then docker compose config >/dev/null; else echo 'Docker CLI absent; runtime container validation skipped.'; fi
if command -v terraform >/dev/null; then terraform fmt -recursive infra/terraform; terraform -chdir=infra/terraform/environments/dev init -backend=false; terraform -chdir=infra/terraform/environments/dev validate; else echo 'Terraform CLI absent; provider validation skipped.'; fi
echo 'All available verification gates passed.'

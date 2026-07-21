@echo off
setlocal
cd /d "%~dp0\.."
uv sync --extra dev --frozen || exit /b 1
uv run ruff check . || exit /b 1
uv run ruff format --check . || exit /b 1
uv run mypy apps packages || exit /b 1
uv run pytest -q || exit /b 1
uv run python scripts\run_evaluations.py --suite release --offline || exit /b 1
uv run python scripts\generate_openapi.py || exit /b 1
call corepack enable || exit /b 1
call pnpm install --frozen-lockfile || exit /b 1
call pnpm --filter @open-civic/web contracts:generate || exit /b 1
call pnpm lint || exit /b 1
call pnpm typecheck || exit /b 1
call pnpm test || exit /b 1
call pnpm build || exit /b 1
uv run python scripts\validate_compose.py || exit /b 1
uv run python scripts\check_terraform_syntax.py || exit /b 1
uv run python scripts\check_terraform_security.py || exit /b 1
uv run python scripts\validate_workflows.py || exit /b 1
uv run python scripts\check_release_readiness.py || exit /b 1
where docker >nul 2>nul
if errorlevel 1 (
  echo Docker CLI not installed; runtime container validation was skipped.
) else (
  docker compose config >nul || exit /b 1
)
where terraform >nul 2>nul
if errorlevel 1 (
  echo Terraform CLI not installed; provider validation was skipped.
) else (
  terraform fmt -recursive infra\terraform || exit /b 1
  terraform -chdir=infra\terraform\environments\dev init -backend=false || exit /b 1
  terraform -chdir=infra\terraform\environments\dev validate || exit /b 1
)
echo All available verification gates passed.

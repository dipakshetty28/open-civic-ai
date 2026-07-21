@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."

where uv >nul 2>nul || (echo ERROR: Install uv from https://docs.astral.sh/uv/ & exit /b 1)
where node >nul 2>nul || (echo ERROR: Install Node.js 22. & exit /b 1)

if not exist .env copy .env.example .env >nul

findstr /C:"packages.applied-caas-gateway1.internal.api.openai.org" uv.lock >nul 2>nul
if not errorlevel 1 (
  echo ERROR: uv.lock contains a private build-environment package registry.
  echo Run scripts\repair-python-lock.cmd, then rerun scripts\bootstrap.cmd.
  exit /b 1
)

uv sync --extra dev --frozen || exit /b 1
call corepack enable || exit /b 1
call pnpm install --frozen-lockfile || exit /b 1
uv run python scripts\generate_openapi.py || exit /b 1
call pnpm --filter @open-civic/web contracts:generate || exit /b 1

echo Bootstrap complete. Review .env before starting services.

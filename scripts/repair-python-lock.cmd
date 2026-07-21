@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."

where uv >nul 2>nul || (
  echo ERROR: Install uv from https://docs.astral.sh/uv/
  exit /b 1
)

set "OPEN_CIVIC_PYPI_INDEX=https://pypi.org/simple"
set "UV_INDEX="
set "UV_INDEX_URL="
set "PIP_INDEX_URL="
set "PIP_EXTRA_INDEX_URL="

if exist .venv rmdir /s /q .venv
if exist uv.lock del /q uv.lock

uv lock --default-index "%OPEN_CIVIC_PYPI_INDEX%" || exit /b 1
uv sync --extra dev --frozen --default-index "%OPEN_CIVIC_PYPI_INDEX%" || exit /b 1

echo Python lockfile regenerated from public PyPI.

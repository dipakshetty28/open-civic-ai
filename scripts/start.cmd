@echo off
setlocal
cd /d "%~dp0\.."
where docker >nul 2>nul || (echo ERROR: Docker Desktop with Compose v2 is required. & exit /b 1)
docker compose config >nul || exit /b 1
docker compose up -d postgres redis opensearch localstack otel-collector || exit /b 1
docker compose run --rm migrate || exit /b 1
docker compose up -d api worker web || exit /b 1
docker compose ps

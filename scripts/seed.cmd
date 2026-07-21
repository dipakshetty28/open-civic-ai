@echo off
setlocal
cd /d "%~dp0\.."
docker compose run --rm api open-civic-seed

@echo off
setlocal
cd /d "%~dp0\.."
uv run pytest -q %*
if errorlevel 1 exit /b %errorlevel%
call pnpm test

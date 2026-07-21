@echo off
setlocal
cd /d "%~dp0\.."
uv run python scripts\run_evaluations.py --suite release --offline

@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0\.."
echo WARNING: This deletes all local OpenCivic AI containers, volumes, indexes, queues, and artifacts.
set /p CONFIRM=Type RESET OPEN CIVIC to continue: 
if /I not "!CONFIRM!"=="RESET OPEN CIVIC" (
  echo Reset cancelled.
  exit /b 1
)
docker compose down -v --remove-orphans || exit /b 1
if exist .data rmdir /s /q .data
mkdir .data\artifacts .data\secrets
echo Local state reset complete.

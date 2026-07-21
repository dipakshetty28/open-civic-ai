#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo 'WARNING: This deletes all local OpenCivic AI containers, volumes, indexes, queues, and artifacts.'
read -r -p 'Type RESET OPEN CIVIC to continue: ' confirmation
[[ "$confirmation" == 'RESET OPEN CIVIC' ]] || { echo 'Reset cancelled.'; exit 1; }
docker compose down -v --remove-orphans
rm -rf .data
mkdir -p .data/artifacts .data/secrets
echo 'Local state reset complete.'

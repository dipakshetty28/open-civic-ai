#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v uv >/dev/null || { echo 'ERROR: uv is required.' >&2; exit 1; }

index_url="${OPEN_CIVIC_PYPI_INDEX:-https://pypi.org/simple}"
rm -rf .venv
rm -f uv.lock

env -u UV_INDEX -u UV_INDEX_URL -u PIP_INDEX_URL -u PIP_EXTRA_INDEX_URL \
  uv lock --default-index "$index_url"
env -u UV_INDEX -u UV_INDEX_URL -u PIP_INDEX_URL -u PIP_EXTRA_INDEX_URL \
  uv sync --extra dev --frozen --default-index "$index_url"

echo 'Python lockfile regenerated from public PyPI.'

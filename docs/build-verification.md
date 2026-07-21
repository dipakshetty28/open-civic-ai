# Build verification record

Verification date: 2026-07-20

Executed successfully in the build environment:

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run mypy apps packages scripts` — 76 source files, no issues
- `uv run pytest -q --cov --cov-report=xml` — 27 passed; 62.49% branch-aware coverage; 60% gate passed
- `uv run python scripts/run_evaluations.py --suite release --offline` — all deterministic answer/citation/abstention checks passed
- deterministic OpenAPI generation and TypeScript client generation — no Git drift
- `pnpm lint`
- `pnpm typecheck`
- `pnpm test` — Vitest passed
- `pnpm build` — Next.js production build completed with all application routes
- Docker Compose structural security validation
- parsing of all 14 Terraform files
- Terraform security assertions
- validation of all 9 GitHub Actions workflows
- release-readiness static checks
- `git diff --check`

One upstream Starlette deprecation warning is emitted by FastAPI's current test-client compatibility layer; it does not fail tests.

Docker and Terraform executables were not installed in the build environment. Therefore these commands were not executed here and remain mandatory on a workstation/CI runner before deployment:

```bat
docker compose config
docker compose build --no-cache
docker compose run --rm migrate
docker compose up -d
docker compose ps
terraform fmt -recursive infra\terraform
terraform -chdir=infra\terraform\environments\dev init -backend=false
terraform -chdir=infra\terraform\environments\dev validate
terraform -chdir=infra\terraform\environments\stage init -backend=false
terraform -chdir=infra\terraform\environments\stage validate
terraform -chdir=infra\terraform\environments\prod init -backend=false
terraform -chdir=infra\terraform\environments\prod validate
```

The repository intentionally does not claim that organization-specific security approval, legal/privacy review, production load evidence, restore rehearsal, DNS ownership, accessibility manual review, or UAT has been completed. Those gates are enforced by `docs/release-checklist.md`.

# OpenCivic AI

OpenCivic AI is a production-oriented, multi-tenant platform for discovering, ingesting, versioning, searching, analyzing, and asking grounded questions over public data. It supports CKAN, Socrata, ArcGIS REST, CSV/JSON, and generic REST sources; preserves immutable raw artifacts and lineage; publishes permission-aware hybrid search; returns cited answers; and runs bounded, approval-aware research workflows.

This repository is a complete deployable baseline, not a demo-only application. Local deterministic models and fixtures are explicitly restricted to local/test profiles. A responsible public launch still requires organization-specific security review, privacy/legal approval, DNS ownership, capacity evidence, a staging restore rehearsal, and user acceptance sign-off.

## Architecture

```mermaid
flowchart LR
  U[Users] --> CF[CloudFront + WAF]
  CF --> ALB[Application Load Balancer]
  ALB --> WEB[Next.js on ECS Fargate]
  ALB --> API[FastAPI on ECS Fargate]
  WEB --> COG[Cognito OIDC]
  API --> RDS[(RDS PostgreSQL + pgvector)]
  API --> OS[(OpenSearch Serverless)]
  API --> S3[(Versioned S3 artifacts)]
  API --> REDIS[(ElastiCache Redis)]
  API --> SQS[SQS queues + DLQs]
  SQS --> WORKER[Ingestion workers on Fargate]
  WORKER --> RDS
  WORKER --> S3
  WORKER --> OS
  API --> MODEL[Bedrock or OpenAI gateway]
  WORKER --> MODEL
  API --> OTEL[OpenTelemetry]
  WORKER --> OTEL
  OTEL --> CW[CloudWatch / X-Ray]
```

The AWS stack is defined in `infra/terraform`. No database, Redis, or OpenSearch endpoint is public. Application tasks use separate least-privilege IAM roles. Database migration runs as a one-shot task rather than from each API replica.

## Repository layout

```text
apps/api              FastAPI HTTP API and authorization boundary
apps/worker           SQS ingestion/indexing worker
apps/web              Next.js App Router product UI
apps/sandbox-runner   HMAC-authorized, no-network analysis runner
packages/domain       models, repositories, configuration, RBAC, audit, jobs
packages/connectors   connector SDK and vendor implementations
packages/retrieval    hybrid retrieval, chunking, citation verification, RAG
packages/model-gateway Bedrock/OpenAI/local adapters and structured outputs
packages/agent-workflows bounded LangGraph research workflow
packages/observability structured logging and OpenTelemetry
packages/contracts    generated OpenAPI contract
migrations            Alembic schema history
infra/terraform       bootstrap, module, and dev/stage/prod environments
tests                 unit, security, contract, integration, E2E, evaluation, load
scripts               Windows CMD-first operations and verification commands
docs                  deployment, security, operation, recovery, and user guides
```

## Prerequisites

For the full local stack install Git, Python 3.12 or 3.13, `uv`, Node.js 22, Corepack, Docker Desktop with Compose v2, and at least 10 GB free memory for containers. Terraform 1.12+ and AWS CLI v2 are required only for AWS deployment.

## Start locally on Windows using VS Code Command Prompt

Open the repository in VS Code, choose **Terminal → New Terminal**, and select **Command Prompt**.

```bat
copy .env.example .env
scripts\bootstrap.cmd
scripts\start.cmd
scripts\migrate.cmd
```

Open:

- Web: `http://localhost:3000`
- API health: `http://localhost:8000/api/v1/health`
- API documentation: `http://localhost:8000/api/docs`

The local login uses the development token from `.env`. It is structurally isolated and rejected by stage/prod configuration validation.

Useful commands:

```bat
scripts\logs.cmd
scripts\test.cmd
scripts\verify-all.cmd
scripts\stop.cmd
scripts\reset.cmd
```

`reset.cmd` requires an explicit confirmation because it deletes local Docker volumes.

## Host-only development

A fast SQLite/local-artifact mode is available for unit work:

```bat
copy .env.example .env
set OPEN_CIVIC_DATABASE_URL=sqlite+aiosqlite:///./.data/open_civic_ai.db
set OPEN_CIVIC_OBJECT_STORE_BACKEND=local
set OPEN_CIVIC_QUEUE_BACKEND=memory
set OPEN_CIVIC_OPENSEARCH_URL=
uv sync --extra dev --frozen
uv run alembic upgrade head
uv run open-civic-api
```

Run the web service in a second terminal:

```bat
corepack enable
pnpm install --frozen-lockfile
pnpm dev
```

## Verify before every commit

```bat
scripts\verify-all.cmd
```

The gate runs Ruff, formatting, strict mypy, Python tests, offline evaluations, OpenAPI generation/drift checks, ESLint, TypeScript, Vitest, Next.js production build, Terraform HCL parsing/security assertions, workflow validation, and release-readiness scans. Docker and Terraform CLI checks run when those executables are installed.

## Configure a real public-data source

1. Sign in and create a workspace.
2. Open **Sources → Register source**.
3. Choose CKAN, Socrata, ArcGIS, file, or generic REST.
4. Store credentials as an AWS Secrets Manager JSON object and save only its ARN/name in `secret_reference`.
5. Run the connection test.
6. Discover datasets and submit an ingestion using a unique idempotency key.
7. Monitor the job until the version is transactionally published.

Credential values are merged only inside the connector process, are never returned by the API, and are redacted from structured logs.

## Deploy to AWS

Read `docs/deployment.md` first. The high-level sequence is:

```bat
cd infra\terraform\bootstrap
terraform init
terraform apply -var="bucket_name=<globally-unique-state-bucket>"

cd ..\environments\dev
copy terraform.tfvars.example terraform.tfvars
terraform init -backend-config=..\..\backend.hcl
terraform plan -out=tfplan
terraform apply tfplan
```

Then configure GitHub repository environments and variables described in `docs/github-configuration.md`. CI uses GitHub OIDC, builds immutable images once, records digests and attestations, deploys dev, and promotes the same digests to stage/prod after protected-environment approval.

## Security model

- Cognito JWT signature, issuer, expiry, token use, and audience/client ID are validated.
- Workspace ID is derived from the route plus server-side membership; client claims are not trusted for tenancy.
- RBAC and source allowlists are enforced before source, dataset, ingestion, search, RAG, and agent access.
- API keys are scrypt-hashed, scoped, expirable, revocable, and shown once.
- Connector egress validates DNS results and blocks private, loopback, metadata, link-local, and special-use addresses.
- SQL is parse-tree validated, read-only, relation-allowlisted, bounded, and never executed by the API in this baseline.
- Agents use a typed state graph, allowlisted tools, hard step/tool budgets, citation checks, and approval gates.
- The sandbox verifies an HMAC manifest, has no network, runs non-root, drops capabilities, and applies CPU/memory/file limits.

See `docs/threat-model.md` and `docs/security-review.md`.

## Production launch status

The codebase can be built, tested, containerized, and deployed through the included infrastructure and pipeline. “Production ready” is not declared solely by repository contents. The final release checklist deliberately blocks launch until external evidence is recorded for security approval, privacy/legal review, DNS/certificate ownership, production capacity, restore rehearsal, and UAT. See `docs/release-checklist.md`.

## License

Apache License 2.0. See `LICENSE`.

### Python lockfile registry repair

The committed `uv.lock` resolves from public PyPI. If a corporate or development environment rewrites it to a private registry that is unavailable on another workstation, regenerate it explicitly:

```bat
scripts\repair-python-lock.cmd
```

On Bash:

```bash
scripts/repair-python-lock.sh
```

The repair command removes the local virtual environment and lockfile, resolves against `https://pypi.org/simple`, and performs a frozen synchronization from the newly generated lock.

# Current-state audit

This repository was generated against the complete OpenCivic AI production specification rather than an earlier prototype. The audit below is the baseline for future changes.

| Area | Current implementation | Decision |
|---|---|---|
| API | FastAPI, typed schemas, problem responses, correlation IDs, rate/body limits, RBAC, source permissions | Preserve; all new routes must reuse authorization dependencies |
| Data | SQLAlchemy 2 async models, Alembic, UUID/UTC fields, version and lineage records | Preserve; schema changes require explicit migrations |
| Identity | Cognito validation in stage/prod, isolated development token locally, hashed scoped API keys | Preserve; development auth cannot pass production config validation |
| Connectors | CKAN, Socrata, ArcGIS, file/URL, generic REST, pagination, timeouts, SSRF controls | Preserve and extend through connector contract tests |
| Ingestion | SQS/outbox-oriented state machine, immutable raw artifacts, retries, idempotency, DLQ metadata | Preserve; publication remains transactional |
| Search/RAG | OpenSearch plus local fallback, chunk/version metadata, permission filters, citation verification | Preserve; provider/index changes require evaluation evidence |
| Models/agents | Bedrock/OpenAI gateway, local deterministic test provider, typed bounded LangGraph flow | Preserve; no direct provider calls outside the gateway |
| Web | Next.js App Router, OIDC callback, typed generated contract, responsive product pages | Preserve; all API contract changes regenerate the client |
| Operations | OpenTelemetry, structured redacted logs, health/readiness, evaluation and release evidence scripts | Extend with environment-specific dashboards and alarms |
| AWS | Terraform for private data services, ECS Fargate, CloudFront/WAF/ALB, S3, SQS/DLQ, Cognito, KMS, backups | Provider validation and a reviewed plan are mandatory before apply |
| Delivery | GitHub OIDC, immutable ECR digests, one-shot migrations, gated promotion and rollback scripts | Configure protected environments before deployment |

No fake production embedding or model path is enabled in stage/prod. Local deterministic providers and fixtures exist only to make offline tests reproducible. External security, legal/privacy, capacity, accessibility, restore, and user-acceptance evidence remains environment-specific and cannot be manufactured by source code.

# Architecture

## Boundaries

The edge boundary is CloudFront and WAF. The application boundary is an ALB routing `/api/*` to FastAPI and all other paths to Next.js. Cognito is the human identity provider. API keys are the machine identity mechanism. The data boundary is RDS, S3, OpenSearch Serverless, and Redis in private/isolated subnets. SQS separates HTTP request latency from ingestion work.

```mermaid
sequenceDiagram
  actor Admin
  participant API
  participant Secrets as Secrets Manager
  participant Q as SQS
  participant W as Worker
  participant S3
  participant DB as PostgreSQL
  participant OS as OpenSearch
  Admin->>API: register source + secret reference
  API->>DB: store non-secret source metadata
  Admin->>API: submit ingestion + idempotency key
  API->>DB: create pending job
  API->>Q: ingestion.requested
  Q->>W: deliver message
  W->>Secrets: resolve connector credential
  W->>S3: write immutable checksum-addressed raw object
  W->>DB: profile and normalize candidate version
  W->>OS: index candidate documents
  W->>DB: publish active version transactionally
```

A failed candidate never replaces the active version. Search and answers always carry a workspace filter and, when configured, a source allowlist. OpenSearch is an acceleration layer; PostgreSQL metadata and immutable S3 artifacts are authoritative.

## Failure modes

- OpenSearch unavailable: ingestion fails before publication; existing metadata remains available. Local PostgreSQL fallback search is used only where configured.
- Model timeout: return a controlled error or abstention; source evidence remains visible.
- Duplicate SQS delivery: the job idempotency key and version checksum prevent duplicate publication.
- Worker death: visibility timeout expires and another worker retries.
- Redis unavailable: cache/rate-limit acceleration degrades; WAF remains the production outer limit.
- Partial index: candidate version is not activated until indexing and evaluation complete.

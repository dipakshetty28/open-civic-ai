# Observability

Structured logs include correlation IDs and redact keys/values containing authorization, token, password, secret, or API-key material. OpenTelemetry instruments FastAPI, HTTPX, Redis, SQLAlchemy, and model/worker boundaries and exports OTLP to the collector. AWS sends traces to X-Ray and metrics/logs to CloudWatch.

Required dashboards: API traffic/error/latency; ALB target health; ECS CPU/memory/restarts; RDS connections/storage/replica/failover; Redis memory/eviction; OpenSearch errors/latency; SQS depth/age/DLQ; ingestion success/duration; model latency/tokens/cost; retrieval/citation/evaluation quality; WAF blocks.

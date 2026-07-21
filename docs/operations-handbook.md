# Operations handbook

## Daily

Review WAF/ALB errors, ECS health, queue age/depth/DLQs, failed ingestions, RDS storage/connections, OpenSearch status, model latency/cost, and SLO burn.

## Failed ingestion

Use correlation/job ID, inspect job state and worker logs, classify connector/auth/rate-limit/schema/storage/index/model failure, correct configuration without editing raw artifacts, and retry with the same job or a new idempotency key according to the runbook. The previous active dataset version remains serving.

## DLQ

Quarantine and inspect the message. Validate tenant/source and job state. Correct the root cause, then redrive only reviewed messages. Do not edit job state directly.

## Security event

Revoke affected API keys/credentials, disable source or user, preserve audit/log evidence, restrict traffic with WAF, rotate secrets, assess data access, and follow organization incident policy.

## On-call escalation

P1: cross-tenant exposure, credential leak, public private-service endpoint, destructive data loss, sustained total outage. P2: major workflow unavailable or growing DLQ. P3: isolated source failure or degraded quality. Escalation contacts are organization-specific and must be configured outside the repository.

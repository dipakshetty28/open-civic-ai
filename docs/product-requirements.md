# Product requirements

## Purpose

OpenCivic AI gives researchers, analysts, journalists, students, public-sector teams, nonprofits, and developers one governed system to connect public-data sources, preserve reproducible versions, search across metadata and records, and receive evidence-grounded answers.

## Required journeys

1. A workspace owner creates a tenant and assigns owner, administrator, data manager, analyst, viewer, or auditor roles.
2. A data manager registers a source, references credentials without exposing them, tests connectivity, discovers datasets, and chooses what to ingest.
3. A worker downloads records with pagination/retry, computes checksums, stores immutable raw artifacts, profiles schema, normalizes records, chunks and embeds content, indexes it, evaluates it, and publishes atomically.
4. A user searches by text, semantic similarity, dataset, source, and metadata while tenancy and source permissions are enforced below the route.
5. A user asks a question and receives either a cited response or an explicit abstention.
6. An approved workflow can perform bounded research and pause for human approval.
7. Operators monitor health, queues, failures, latency, model usage, quality, security events, and SLOs.
8. Releases are promoted only after tests, evaluations, security scans, migration checks, and health verification pass.

## Nonfunctional requirements

- Multi-AZ data services and at least two application replicas in stage/prod.
- Idempotent jobs, retries with backoff, DLQs, immutable raw objects, reproducible versions, and transactional publication.
- P95 API latency target under 1 second for metadata/search excluding external model latency; availability objective 99.9% after launch evidence.
- Recovery targets: RPO 15 minutes for metadata, zero logical loss for versioned S3 objects, RTO 4 hours pending measured restore rehearsal.
- WCAG 2.2 AA target with manual sign-off required.
- No production-local identity, local model, local storage, custom AWS service endpoint, or public data service.

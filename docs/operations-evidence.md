# Operations and release evidence

Each deployment retains:

- Git SHA and immutable image digest manifest
- container provenance/SBOM and vulnerability results
- migration task ARN, logs, exit status, and schema revision
- ECS task definition revisions and deployment events
- health/readiness and synthetic test output
- evaluation suite, prompt/model/index/dataset versions, quality, cost, and latency results
- Terraform plan/validate output and approved change ticket
- rollback target task revisions and index aliases
- backup/restore rehearsal date and RPO/RTO result
- external security, legal/privacy, accessibility, capacity, and UAT approvals

Evidence is uploaded as immutable GitHub Actions artifacts and, for production, copied to an organization-controlled retention location. Secrets, tokens, raw restricted records, and full user prompts are excluded.

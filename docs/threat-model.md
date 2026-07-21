# Threat model

## Assets

Tenant metadata, source credentials, private/public dataset records, immutable raw artifacts, embeddings, prompt/model configurations, API keys, audit evidence, infrastructure state, and deployment credentials.

## Main threats and controls

| Threat | Control |
|---|---|
| Cross-tenant/IDOR | Workspace membership resolved server-side; all tenant queries require workspace filter; integration tests fail closed. |
| Source-level data leakage | Membership/API-key source allowlists are intersected and applied before connectors, jobs, datasets, search, RAG, and agents. |
| Stolen API key | Random key shown once, scrypt hash at rest, expiry/revocation/last-used fields, scoped workspace and sources. |
| SSRF/cloud metadata access | Scheme/host allowlist, DNS resolution, redirect revalidation, block private/loopback/link-local/reserved/metadata destinations. |
| Prompt injection | Retrieved content is treated as evidence, never instructions; tools are not exposed to the model; citations are verified. |
| Unsafe SQL | sqlglot AST validation, SELECT-only, relation allowlist, function denylist, join and row limits; no unrestricted DB tool. |
| Queue replay | Idempotency key, checksum uniqueness, state transitions, visibility timeout, DLQ. |
| Credential disclosure | Secret references only in DB; values resolved just-in-time; response filtering and log redaction. |
| Supply-chain compromise | Lockfiles, Dependabot, dependency review, CodeQL, container scan, SBOM, provenance attestation. |
| Privilege escalation in containers | Non-root, dropped capabilities, no-new-privileges, read-only filesystem, task-specific IAM. |
| Destructive Terraform | Remote encrypted state/locking, protected environments, deletion protection, backups, production approval. |

## Residual risks

Manual cloud configuration drift, novel prompt attacks, provider outages, incorrect data licenses, weak organization-side Cognito policy, and unmeasured workload peaks require operational review. Public launch requires an external security assessment and data/privacy approval.

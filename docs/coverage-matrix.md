# Requirement coverage matrix

| Requirement | Code | Tests/checks | Documentation | Operational evidence owner |
|---|---|---|---|---|
| Cognito, tenancy, RBAC, source permissions, API keys | `apps/api/security.py`, domain models | security/integration tests | threat model, config | Security + platform |
| Immutable/versioned data and lineage | ingestion, models, S3 | ingestion/migration tests | ingestion, data model | Data platform |
| CKAN/Socrata/ArcGIS/files/REST | connector packages | connector contract tests | connector guides | Connector owner |
| Hybrid search and filtering | retrieval package | unit/integration | retrieval guide | Search owner |
| Structured grounded answers/citations | model gateway, QA | evaluation/security | retrieval/evaluation | AI quality |
| Bounded agent and approval | agent workflows | unit/integration | agent governance | AI platform |
| Safe analysis | SQL validator, sandbox | security tests | analysis security | Security |
| Reliability, queues, DLQs, recovery | worker, Terraform | chaos/load/static | operations/DR | SRE |
| Observability/SLOs | observability, Terraform alarms | telemetry/config checks | observability/SLO | SRE |
| AWS private infrastructure | Terraform | HCL/security/validate/plan | AWS architecture | Cloud platform |
| Immutable CI/CD and rollback | workflows | workflow validation | release/rollback | Release manager |
| Accessibility | web | component/E2E + manual pending | accessibility report | Product |
| Privacy/retention | configuration and storage lifecycle | review gate | privacy policy | Data owner/legal |

# OpenCivic AI engineering contract

Treat this repository as production software. Do not add demo-only production paths, unversioned prompts, ad hoc database schema creation, unsafe SQL execution, cross-tenant queries, unbounded agent loops, or untested connectors.

Before editing, inspect the closest scoped `AGENTS.md`. Every change must preserve tenant isolation, auditability, deterministic migrations, typed contracts, secure defaults, observability, rollback, and documentation. Local development substitutes are allowed only when configuration validation prevents them from being selected in `stage` or `prod`.

Required checks before a merge:

```cmd
scripts\verify-all.cmd
```

Never commit secrets. Production credentials belong in AWS Secrets Manager or task-role credentials. Every externally visible behavior needs tests. Any command not run must be reported exactly.

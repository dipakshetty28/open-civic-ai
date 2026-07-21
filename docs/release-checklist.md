# Production release checklist

## Automated evidence

- [ ] Python install is frozen; Ruff, formatting, strict mypy, and all tests pass.
- [ ] OpenAPI/generated client has no drift; web lint/type/test/build/E2E pass.
- [ ] Offline release evaluation and citation/security gates pass.
- [ ] Container images run non-root and pass vulnerability policy; SBOM/provenance retained.
- [ ] Terraform fmt/init/validate/security/plan pass for target environment.
- [ ] Migration one-shot succeeds and rolling-deploy compatibility is reviewed.
- [ ] Health, synthetic, real-source ingestion, lineage, search, answer, citation, and export checks pass.
- [ ] Load/soak results meet budgets; dashboards and alarms are active.
- [ ] Backup restore and rollback rehearsals have evidence.

## External approvals that cannot be satisfied by code alone

- [ ] Organization security and penetration-test approval.
- [ ] Privacy/legal/data-license and retention approval.
- [ ] DNS/certificate/account ownership approval.
- [ ] Production capacity and cost approval.
- [ ] Accessibility manual review.
- [ ] User acceptance and support/on-call readiness.

Do not label the deployment production-ready while any applicable item is unrecorded. Mark the exact gate pending and keep traffic restricted.

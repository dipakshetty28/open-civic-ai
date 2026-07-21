# Release process

Pull requests run code quality, tests, contracts, web build, security checks, evaluations, Terraform checks, and container builds. Main builds immutable images once, pushes them to ECR, records digests/SBOM/provenance, runs dev migration, deploys dev, and verifies health. Stage/prod workflows accept the recorded digests; they do not rebuild.

Database changes use expand/migrate/contract. A release may add nullable columns/tables/indexes first; backfill separately; deploy readers/writers compatible with both schemas; remove old schema only in a later approved release.

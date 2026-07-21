# API and message versioning

The public API is rooted at `/api/v1`. OpenAPI is generated deterministically into `packages/contracts/openapi.json`, then converted into `apps/web/src/generated/api.ts`. CI fails when generation produces an uncommitted diff.

Compatible changes may add optional request fields, response fields, endpoints, and enum values only when clients are tolerant. Removing or renaming fields, changing types or semantics, tightening validation, or changing status/error behavior requires a new API version or a documented compatibility window.

Queue payloads carry a schema version. Consumers must accept the current and immediately previous version during rolling deployment. A producer may emit a new version only after compatible consumers are deployed. Idempotency and correlation fields are never repurposed.

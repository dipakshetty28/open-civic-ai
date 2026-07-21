# API guide

The OpenAPI document is generated at `packages/contracts/openapi.json` and served in non-production at `/api/openapi.json`. Human requests use `Authorization: Bearer <Cognito token>`. Machine requests use `X-API-Key`. Workspace APIs are under `/api/v1/workspaces/{workspace_id}` and never trust a workspace claim from the client.

Errors use RFC 7807-style `application/problem+json` with status, title, detail, instance, and correlation ID. Mutating ingestion requests require an idempotency key in the payload. API-key plaintext is returned only by the creation response.

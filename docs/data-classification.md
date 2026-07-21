# Data classification

| Class | Examples | Handling |
|---|---|---|
| Public | Published civic records, public metadata | May be indexed and displayed after license/source review. |
| Internal | Job status, operational metrics, non-public config | Tenant-authorized access; encrypted in transit/at rest. |
| Confidential | Private portal data, unpublished records, audit details | Source allowlist, least privilege, retention approval, no public cache. |
| Restricted secret | API keys, source credentials, OIDC material | Secrets Manager or hash only; never log or return after creation. |

Workspace owners are responsible for ensuring a source may legally be copied, embedded, retained, and presented. The platform stores provenance and source links but does not replace license review.

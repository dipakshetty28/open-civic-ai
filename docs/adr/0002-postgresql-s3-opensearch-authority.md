# ADR 0002: Authoritative stores

Status: accepted.

PostgreSQL is authoritative for transactional metadata and publication pointers. Versioned S3 is authoritative for immutable source/processed artifacts. OpenSearch is rebuildable retrieval acceleration. Redis is disposable cache/coordination. This prevents an index/cache failure from becoming data loss.

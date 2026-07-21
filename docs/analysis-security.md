# Structured analysis security

The API only validates read-only SQL; it does not expose arbitrary execution. Validation allows one SELECT/UNION/subquery, rejects comments and DDL/DML/administrative commands, enforces an allowlist of relations, blocks dangerous functions, limits joins, and inserts/caps a literal LIMIT.

Optional non-SQL aggregates run in the sandbox runner from a signed manifest. The image has no network, a read-only filesystem, non-root user, dropped Linux capabilities, no-new-privileges, PID/memory/CPU/file limits, and a small operation allowlist.

# Data model and invariants

The SQLAlchemy model in `packages/domain` is the authoritative model and Alembic is the only schema delivery path.

Core tenancy entities are users, workspaces, memberships, source connections, and API keys. Memberships and API keys may grant all sources or an explicit source allowlist. Every tenant-owned repository requires a workspace context.

A dataset belongs to one source. A dataset version is identified by dataset, monotonically increasing version number, and checksum. Raw artifacts are immutable checksum-addressed S3 objects. Normalized records and search documents reference a dataset version. Publication changes only the dataset active-version pointer after storage, validation, indexing, and evaluation succeed.

Jobs include a unique workspace idempotency key, state, heartbeat, attempt/error details, progress, and cancellation fields. Audit events and outbox events are append-oriented. Query sessions, answers, and citations preserve the retrieval and model versions used for a response.

PostgreSQL production uses UUIDs, UTC timestamps, foreign keys, unique constraints, indexes, pgvector, and encrypted storage. SQLite exists only for fast tests and host-only development.

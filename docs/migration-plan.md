# Migration strategy

The included schema is a fresh production baseline. Future changes use explicit Alembic revisions and expand/migrate/contract. Never invoke application `create_all` at runtime. Migration runs once from CI/CD, not from API replicas. Backups and downgrade/forward-fix strategy are reviewed before apply. Production destructive changes require a staging restore rehearsal.

# Rollback

Application rollback updates ECS services to the previous known-good task definition/image digest and waits for stable health. Prompt/model/retrieval rollback restores the previous versioned configuration and index alias. Dataset publication rollback switches to a verified prior immutable version through an audited operation.

Database rollback is not assumed safe. Prefer forward fixes and expand/contract migrations. A destructive migration requires a tested restore plan and explicit maintenance approval. If a migration is backward-compatible, application rollback can proceed without schema rollback.

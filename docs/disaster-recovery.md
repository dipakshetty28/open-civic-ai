# Disaster recovery

Target RPO/RTO are 15 minutes/4 hours until a measured rehearsal replaces them. RDS automated backups and AWS Backup protect metadata. Versioned S3 protects raw/processed artifacts. Terraform, ECR digests, prompt/model configuration, and OpenSearch index aliases are release evidence.

Recovery order:

1. Declare incident, freeze deployment and source synchronization.
2. Select a clean release digest and recovery manifest.
3. Restore RDS to a new instance and validate schema/checksums.
4. Restore/verify S3 versioned objects and permissions.
5. Recreate private infrastructure through Terraform when needed.
6. Rebuild OpenSearch from published database versions/S3 artifacts; do not treat the index as authoritative.
7. Deploy migration-compatible services with traffic disabled.
8. Run integrity, tenant, source, ingestion, search, answer, and citation smoke.
9. Switch DNS/traffic, monitor, and document actual RPO/RTO.

Never run chaos or restore scripts against production by default.

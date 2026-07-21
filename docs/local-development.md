# Local development

Use Windows VS Code Command Prompt as the primary path.

```bat
copy .env.example .env
scripts\bootstrap.cmd
scripts\start.cmd
scripts\migrate.cmd
```

Docker services are PostgreSQL with pgvector, Redis, OpenSearch, LocalStack for S3/SQS/EventBridge/Secrets Manager/KMS, OTel Collector, API, worker, and web. The sandbox profile is opt-in.

Container-to-container URLs use service names, never `localhost`. Local credentials are test-only. LocalStack initializes the artifact bucket, queue/DLQ, and a sample connector secret. Production configuration validation rejects LocalStack endpoints.

To inspect:

```bat
scripts\logs.cmd
curl http://localhost:8000/api/v1/ready
```

To reset, run `scripts\reset.cmd` and type the exact confirmation. This deletes local database, search, queue, cache, and artifact volumes.

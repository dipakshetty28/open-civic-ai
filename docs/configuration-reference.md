# Configuration reference

All backend variables use the `OPEN_CIVIC_` prefix. `.env.example` contains the complete local set.

Critical production values:

- `ENVIRONMENT=stage|prod`
- `AUTH_MODE=cognito`, `COGNITO_ISSUER`, `COGNITO_AUDIENCE`
- database host/name/user/password or `DATABASE_URL`
- `SECRET_BACKEND=secretsmanager`
- `OBJECT_STORE_BACKEND=s3`, S3 bucket/region
- `QUEUE_BACKEND=sqs`, queue URL
- Redis and OpenSearch private endpoints
- `MODEL_PROVIDER=bedrock|openai`, model and embedding names
- CORS/public URL and OTel endpoint

The validator rejects local identity, local models, SQLite, local storage/queue, missing Cognito, missing OpenSearch, and custom AWS endpoints in stage/prod. Secrets are excluded from validation output.

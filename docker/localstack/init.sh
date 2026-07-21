#!/bin/sh
set -eu
awslocal s3api create-bucket --bucket open-civic-ai-local >/dev/null 2>&1 || true
awslocal s3api put-bucket-versioning --bucket open-civic-ai-local --versioning-configuration Status=Enabled
awslocal sqs create-queue --queue-name open-civic-ingestion-dlq >/dev/null
DLQ_ARN=$(awslocal sqs get-queue-attributes --queue-url http://localhost:4566/000000000000/open-civic-ingestion-dlq --attribute-names QueueArn --query 'Attributes.QueueArn' --output text)
awslocal sqs create-queue --queue-name open-civic-ingestion --attributes "{\"RedrivePolicy\":\"{\\\"deadLetterTargetArn\\\":\\\"${DLQ_ARN}\\\",\\\"maxReceiveCount\\\":\\\"5\\\"}\",\"VisibilityTimeout\":\"120\"}" >/dev/null

awslocal secretsmanager create-secret \
  --name open-civic-ai-local/sources/example \
  --secret-string '{"headers":{"X-Example-Key":"local-development-only"}}' >/dev/null 2>&1 || true

# AWS cost model

Primary drivers are NAT gateways/data transfer, ECS vCPU/memory, RDS instance/storage/IO/backups, OpenSearch Serverless OCUs, ElastiCache nodes, model tokens/embeddings, S3 storage/requests, CloudFront/WAF traffic, and logs/metrics/traces.

Dev intentionally uses one NAT, one replica, and smaller data services; stage/prod use HA settings. Monthly AWS Budgets are code-defined but are not hard spending caps. Before apply, create a Terraform plan and estimate with current regional pricing. After deployment, enable cost allocation tags and review cost per workspace, ingestion, indexed record, search, and answer.

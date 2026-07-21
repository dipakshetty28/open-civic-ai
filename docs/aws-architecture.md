# AWS architecture and Terraform

`infra/terraform/modules/platform` creates the network, edge, identity, compute, data, messaging, observability, backup, and budget layers. Environment wrappers set different replica counts, instance sizes, NAT topology, retention, and deletion protection.

Production uses at least two AZs, public ALB subnets, private ECS subnets, isolated database/cache subnets, VPC endpoints, private RDS/Redis/OpenSearch Serverless, encrypted S3/SQS/logs, Cognito, WAF/CloudFront, ECS Fargate services, one-shot migration task, autoscaling, alarms, AWS Backup, and Budgets.

The current edge certificate design expects `us-east-1`. For another application region, split the CloudFront/ACM resources into an aliased `us-east-1` provider. Review the plan, account quotas, engine/model availability, cost, and organization controls before apply.

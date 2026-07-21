# AWS deployment guide

This guide deploys the repository into AWS `us-east-1`. The current Terraform baseline intentionally requires `us-east-1` so the CloudFront distribution, CloudFront-scoped WAF, and ACM certificate are created by one provider configuration. Use separate AWS accounts for dev, stage, and production when possible.

## 1. Required tools and ownership

Install Git, Docker Desktop, Python 3.12/3.13, uv, Node.js 22, Corepack, Terraform 1.12+, AWS CLI v2, and GitHub CLI if desired. You need authority over an AWS account, a Route 53 public hosted zone, a DNS name for each environment, GitHub repository environments, budget owners, security approvers, and an on-call owner.

Confirm locally from VS Code Command Prompt:

```bat
aws --version
terraform version
docker version
docker compose version
uv --version
node --version
pnpm --version
```

Configure an AWS SSO or short-lived administrator session for the one-time bootstrap. Never create access keys for GitHub Actions.

## 2. Run repository verification

```bat
copy .env.example .env
scripts\bootstrap.cmd
scripts\verify-all.cmd
```

Docker and Terraform provider checks require their CLIs. Do not proceed if local unit, contract, security, generated-contract, or production build checks fail.

## 3. Bootstrap encrypted Terraform state

Choose globally unique names. From `infra\terraform\bootstrap`:

```bat
terraform init
terraform plan -var="bucket_name=<company-open-civic-terraform-state>" -out=tfplan
terraform apply tfplan
```

Copy `infra\terraform\backend.hcl.example` to a private local `backend.hcl`, set the bucket, DynamoDB lock table, region, and environment-specific state key. The file is ignored by Git. Restrict the bucket/table/KMS key to deployment roles and break-glass administrators.

## 4. Prepare dev variables

```bat
cd ..\environments\dev
copy terraform.tfvars.example terraform.tfvars
```

Set:

- `region = "us-east-1"`
- `domain_name`, for example `dev.civic.example.org`
- the Route 53 `hosted_zone_id`
- an alarm subscription email
- digest-qualified image references after the bootstrap build

Never use mutable `latest` tags and never commit `terraform.tfvars`, state, plan files, or credentials.

## 5. Bootstrap ECR before the first complete apply

The complete ECS configuration requires immutable image digests, while ECR is created by Terraform. For the first environment only, initialize Terraform and create the ECR repositories as an explicit bootstrap phase:

```bat
terraform init -backend-config=..\..\backend.hcl
terraform plan -target=module.platform.aws_ecr_repository.app -out=ecr-bootstrap.tfplan
terraform apply ecr-bootstrap.tfplan
```

This targeted apply is permitted only for first-time ECR bootstrap and must be followed by a normal full plan. Retrieve repository URLs:

```bat
aws ecr describe-repositories --query "repositories[?starts_with(repositoryName, 'open-civic-ai-dev/')].[repositoryName,repositoryUri]" --output table
```

Authenticate and build locally for the first deployment:

```bat
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account>.dkr.ecr.us-east-1.amazonaws.com
docker build -f apps/api/Dockerfile -t <api-repo>:bootstrap .
docker build -f apps/worker/Dockerfile -t <worker-repo>:bootstrap .
docker build -f apps/web/Dockerfile -t <web-repo>:bootstrap .
docker build -f apps/sandbox-runner/Dockerfile -t <sandbox-repo>:bootstrap .
docker push <api-repo>:bootstrap
docker push <worker-repo>:bootstrap
docker push <web-repo>:bootstrap
docker push <sandbox-repo>:bootstrap
```

Resolve each digest:

```bat
aws ecr describe-images --repository-name open-civic-ai-dev/api --image-ids imageTag=bootstrap --query "imageDetails[0].imageDigest" --output text
```

Put `<repository-url>@sha256:<digest>` values into `terraform.tfvars`. After the initial environment exists, use the GitHub build/promotion workflows rather than local pushes.

## 6. Validate and apply the full environment

```bat
terraform fmt -recursive ..\..
terraform validate
uv run python ..\..\..\scripts\check_terraform_security.py
terraform plan -out=tfplan
terraform show -no-color tfplan > tfplan.txt
```

Review the plan for account, region, DNS, CIDRs, IAM wildcard actions, KMS keys, data retention, deletion protection, NAT count, RDS class/storage, Redis class, OpenSearch Serverless, SQS/DLQs, WAF, budgets, backup, and all image digests. Obtain approval, then:

```bat
terraform apply tfplan
```

The apply creates private database/cache/search services, ECS task definitions/services, CloudFront/WAF/ALB, Cognito, S3, SQS/DLQs, EventBridge, KMS, CloudWatch/X-Ray, backups, budget, alarms, and ECR.

## 7. Source credentials and model configuration

RDS creates and rotates its master secret. Source connector credentials must be JSON objects in Secrets Manager under the environment prefix allowed by the task IAM policy, for example:

```bat
aws secretsmanager create-secret ^
  --name open-civic-ai-dev/sources/my-ckan ^
  --kms-key-id <terraform-kms-key-arn> ^
  --secret-string "{\"headers\":{\"Authorization\":\"Bearer REPLACE\"}}"
```

Save only the secret name/ARN as `secret_reference` through the source API. Do not place connector secrets in source configuration, Terraform variables, task environment values, or GitHub variables.

Bedrock is the default AWS provider and uses task IAM. Enable selected model access in the account and update the approved model IDs in Terraform. For OpenAI, add a dedicated Secrets Manager secret and a reviewed Terraform task-secret mapping; never store the key in the database.

## 8. Configure Cognito and bootstrap the first administrator

Terraform outputs the user-pool and client IDs. Create the first user through the Cognito console or CLI, enforce MFA according to organization policy, sign in through the hosted UI, then create the first workspace. Workspace ownership is stored in PostgreSQL; Cognito groups are not trusted as tenant authorization.

## 9. Configure GitHub OIDC and protected environments

Create one deployment role per environment. Its trust policy must restrict GitHub's OIDC subject to the exact repository and environment. Grant only ECR push, ECS task-definition/deployment, migration task execution, read-only health evidence, and artifact evidence permissions required by the workflow.

Configure variables from `docs/github-configuration.md`. Protect `main`; require CI/security/infrastructure checks; require reviewers for stage and production.

## 10. First migration and service verification

For the initial full Terraform apply, run the migration task before accepting traffic. The GitHub deployment workflow does this automatically. To run manually, use the output task definition, private subnets, and security group:

```bat
aws ecs run-task --cluster <cluster> --launch-type FARGATE --task-definition <migration-task-arn> --network-configuration "awsvpcConfiguration={subnets=[<subnet1>,<subnet2>],securityGroups=[<sg>],assignPublicIp=DISABLED}"
```

Wait for exit code zero and inspect CloudWatch logs. Then verify:

```bat
curl --fail https://<domain>/api/backend/api/v1/health
curl --fail https://<domain>/api/backend/api/v1/ready
```

Verify Cognito login, workspace creation, source creation/connectivity, dataset ingestion, immutable artifact/version lineage, search, cited answer, audit events, DLQ alarms, dashboards, and budget notifications.

## 11. Stage and production promotion

Run `build.yml` from `main`. It emits `release-manifest.json` with image digests and attestations. Supply that build run ID to `deploy-dev.yml`. After dev evidence passes, supply the same build run ID to `promote-stage.yml`; after staging, use `promote-prod.yml` with the approved change ticket. No workflow rebuilds images during promotion.

Production approval requires the complete `docs/release-checklist.md`, including real-source E2E evidence, security/privacy approvals, load and cost evidence, backup/restore rehearsal, accessibility review, UAT, and on-call readiness.

## 12. Rollback

Application rollback registers or selects an explicitly approved prior task definition and runs:

```bat
set ECS_CLUSTER=<cluster>
set ECS_API_SERVICE=<api-service>
uv run python scripts\rollback_ecs.py --service api --task-definition <previous-task-definition-arn>
```

Repeat for web/worker as required. OpenSearch uses the previous index alias. Prompt/model configuration promotion is independently reversible. Database downgrades are not automatic; migrations must be expand/contract compatible, and destructive rollback uses a reviewed forward-fix or restore procedure. See `docs/rollback.md`.

## 13. Teardown

Production teardown is a controlled data-lifecycle event. Disable traffic, stop scheduled ingestion, export audit/evidence, apply retention/legal-hold decisions, snapshot/backup, disable deletion protection through an approved change, destroy compute/search/cache, and delete retained data only after approval. Never use `terraform destroy` against production as an ad hoc cost-saving action.

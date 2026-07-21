# GitHub configuration

Create protected environments named `dev`, `stage`, and `production`. Stage and production require reviewers; production should prevent self-approval and restrict deployment branches to protected release refs.

## Environment variables

Configure these in each GitHub environment:

- `AWS_REGION`
- `AWS_DEPLOY_ROLE_ARN`
- `ECR_PREFIX`, for example `open-civic-ai-dev`
- `APPLICATION_URL`
- `ECS_CLUSTER`
- `ECS_API_SERVICE`, `ECS_WEB_SERVICE`, `ECS_WORKER_SERVICE`
- `ECS_API_TASK_FAMILY`, `ECS_WEB_TASK_FAMILY`, `ECS_WORKER_TASK_FAMILY`
- `ECS_MIGRATION_TASK_FAMILY`
- `ECS_SUBNET_IDS`, comma-separated private subnet IDs
- `ECS_SECURITY_GROUP_IDS`, comma-separated security group IDs

Use the Terraform outputs to populate names and IDs. Do not store AWS access keys. The OIDC role trust policy must constrain `token.actions.githubusercontent.com` by audience, exact repository, and approved environment or branch.

## Repository controls

Protect `main`; require CI, infrastructure, container, evaluation, and security checks; require reviewed pull requests and resolved conversations; block force pushes; enable dependency graph, Dependabot, secret scanning, push protection, CodeQL, and immutable release tags.

## Release flow

1. `build.yml` builds and attests each image once and emits `release-manifest.json` with digest-qualified references.
2. `deploy-dev.yml` consumes the build run ID, runs the one-shot migration, deploys dev, and records evidence.
3. `promote-stage.yml` reuses the same manifest after approval.
4. `promote-prod.yml` requires a protected-environment approval and release/change ticket, then deploys that same digest set.
5. Use `scripts/rollback_ecs.py` only with an explicitly approved prior task definition. Database downgrade is never automatic.

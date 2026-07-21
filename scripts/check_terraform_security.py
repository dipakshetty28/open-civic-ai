from __future__ import annotations

import re
from pathlib import Path

REQUIRED_PATTERNS = {
    "private RDS": r"publicly_accessible\s*=\s*false",
    "RDS deletion protection": r"deletion_protection\s*=\s*var\.enable_deletion_protection",
    "S3 public access block": r'resource\s+"aws_s3_bucket_public_access_block"\s+"artifacts"',
    "SQS DLQs": r'resource\s+"aws_sqs_queue"\s+"dlq"',
    "WAF": r'resource\s+"aws_wafv2_web_acl"\s+"main"',
    "CloudFront": r'resource\s+"aws_cloudfront_distribution"\s+"main"',
    "Cognito": r'resource\s+"aws_cognito_user_pool"\s+"main"',
    "service task roles": r'resource\s+"aws_iam_role"\s+"api"',
    "OpenSearch VPC endpoint": r'resource\s+"aws_opensearchserverless_vpc_endpoint"\s+"main"',
    "AWS Backup": r'resource\s+"aws_backup_plan"\s+"main"',
    "budget": r'resource\s+"aws_budgets_budget"\s+"monthly"',
    "Secrets Manager boundary": r'OPEN_CIVIC_SECRET_BACKEND"\s*,\s*value\s*=\s*"secretsmanager"',
}

FORBIDDEN_PATTERNS = {
    "public database": r"publicly_accessible\s*=\s*true",
    "open database ingress": r'cidr_ipv4\s*=\s*"0\.0\.0\.0/0"[\s\S]{0,160}from_port\s*=\s*5432',
    "static AWS access key": r"AWS_ACCESS_KEY_ID\s*=\s*AKIA",
}


def main() -> None:
    text = "\n".join(
        path.read_text(encoding="utf-8") for path in Path("infra/terraform").rglob("*.tf")
    )
    missing = [name for name, pattern in REQUIRED_PATTERNS.items() if not re.search(pattern, text)]
    forbidden = [name for name, pattern in FORBIDDEN_PATTERNS.items() if re.search(pattern, text)]
    if missing or forbidden:
        messages = []
        if missing:
            messages.append("Missing controls: " + ", ".join(missing))
        if forbidden:
            messages.append("Forbidden controls found: " + ", ".join(forbidden))
        raise SystemExit("\n".join(messages))
    print("Terraform security assertions passed.")


if __name__ == "__main__":
    main()

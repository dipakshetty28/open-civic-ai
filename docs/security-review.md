# Security review

Implemented controls include OIDC verification, tenant/source authorization, hashed API keys, immutable artifacts, Secrets Manager, KMS, private AWS data services, WAF, SSRF defense, safe SQL validation, bounded agents, isolated sandbox, structured redaction, dependency/container/IaC scans, OIDC deployment, and append-oriented audit records.

Pending before public production launch: external penetration test, organization IAM/Cognito review, WAF tuning using real traffic, privacy counsel approval, data-license review, incident tabletop, dependency exception review, and evidence that all high/critical findings are closed or formally accepted.

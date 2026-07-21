# Privacy and retention

OpenCivic AI is intended for civic/public data but can connect to authenticated sources. Workspace owners must classify each source and define legal basis, license, permitted users, retention, deletion, and export rules before ingestion.

Recommended defaults: raw/versioned artifacts retained according to source policy; exports expire after 30 days; application logs 90 days in stage and 365 days in production; audit records at least one year; revoked API-key hashes retained for audit; model prompts/responses stored only as documented query/answer records. Deletion must preserve required audit evidence and honor S3 version/object-lock decisions.

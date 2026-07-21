# Backup and restore rehearsal

Quarterly in staging: create a recovery manifest, take/identify an RDS snapshot, verify S3 versioning, restore to isolated names, rebuild an index, deploy the pinned image digest, run end-to-end checks, measure duration/data gap, and destroy rehearsal resources after evidence retention. A production launch is blocked until one successful rehearsal is attached.

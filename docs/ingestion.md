# Ingestion lifecycle

States: pending, discovering, downloading, validating, normalizing, indexing, evaluating, publishing, succeeded, failed, or cancelled.

The worker resolves the source secret, retrieves and streams records, creates a canonical JSONL checksum, stores an immutable object, profiles fields, finds or creates the dataset, creates a candidate version, persists normalized records, creates chunks/embeddings, indexes documents, records evaluation, and only then switches the active version. Duplicate content reuses the existing version. Failures record a bounded error and leave the prior active version untouched.

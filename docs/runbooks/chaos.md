# Local-safe chaos runbook

Start the local stack and a test ingestion. Then, one scenario at a time: restart the worker during processing; stop OpenSearch before publication; stop Redis during API traffic; inject a model timeout; duplicate an ingestion queue message. Verify retries, bounded error states, no duplicate version, no active-version replacement on partial failure, and recovery after dependency restart. Never substitute a production endpoint or AWS profile.

# DLQ runbook

Alarm on any visible message. Capture queue, message ID, receive count, job ID, correlation ID, and timestamps. Inspect without exposing payload secrets. Confirm the root cause is fixed and the job is safe/idempotent. Redrive to the source queue in a controlled batch, monitor completion, and attach evidence to the incident. Delete only messages proven obsolete.

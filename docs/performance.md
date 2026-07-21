# Performance strategy

Load profiles cover health, search, questions, source discovery, ingestion submission, and job polling. Measure p50/p95/p99, throughput, errors, queue age, model latency/cost, DB pool saturation, OpenSearch latency, ECS CPU/memory, and cache hit rate.

Do not scale on CPU alone. API scaling uses CPU, memory, ALB request count, and latency alarms. Worker scaling uses SQS visible messages and oldest-message age. Database/OpenSearch sizing follows measured query/index behavior. `tests/performance/smoke.js` is a safe initial k6 health profile; staging adds authenticated workloads and representative datasets.

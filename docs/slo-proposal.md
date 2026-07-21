# SLO proposal

Initial objectives, activated only after staging and production measurement:

- API availability: 99.9% monthly, excluding approved maintenance.
- Metadata/search P95: less than 1 second at the defined reference load.
- Grounded-answer P95: less than 12 seconds, including model provider.
- Ingestion acceptance: 99.5% of valid supported sources complete without operator repair.
- Queue age: P95 below 5 minutes during normal operation.
- Citation validity: 100% of returned claim citation IDs resolve to authorized retrieved evidence.
- Recovery: RPO 15 minutes for RDS metadata, RTO 4 hours after a measured staging rehearsal.

Error-budget policy: at 50% burn, freeze risky releases; at 100%, stop feature promotion until reliability work is complete.

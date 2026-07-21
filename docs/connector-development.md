# Connector development

A connector implements health, discovery, dataset metadata retrieval, and streamed record iteration. It declares capabilities for discovery, metadata, schema inspection, pagination, incremental sync, private access, streaming, geospatial data, and attachments.

Every connector must pass common contract tests for pagination, retries, malformed responses, rate limits, timeout, cleanup, and deterministic identifiers. It must use `SafeAsyncClient` for outbound HTTP, preserve original source identifiers/links/metadata, and never log credential values. Add recorded fixtures; live tests must be opt-in through environment variables.

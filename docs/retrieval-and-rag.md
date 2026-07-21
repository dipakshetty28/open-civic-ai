# Retrieval and grounded answers

Search combines lexical overlap and embeddings in the local fallback and publishes documents to OpenSearch for AWS retrieval. All candidates are filtered by workspace, explicit datasets, and authorized sources before scoring. Retrieval versions are recorded.

Question answering converts top hits to bounded evidence objects. The gateway must return a typed answer with claims and citation IDs. Every citation ID is resolved against the authorized hit set. Any unknown citation causes an abstention instead of returning an unsupported answer. Answer, provider/model, prompt version, cost, latency, and citation context are persisted.

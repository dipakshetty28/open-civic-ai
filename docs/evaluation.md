# Evaluation and release gates

Offline smoke evaluates deterministic embeddings, typed output, citation presence, abstention, fake-citation rejection, latency, and zero external cost. Staging release evaluation adds real approved sources and pinned model/prompt/index versions.

A model, prompt, embedding, reranker, or retrieval configuration may be promoted only when regression metrics meet the approved threshold. Reports must record code digest, dataset version, provider/model, prompt version, index version, latency, token/cost, retrieval quality, answer quality, citation validity, and reviewer.

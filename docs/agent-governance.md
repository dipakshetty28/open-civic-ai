# Agent governance

The research workflow is a typed LangGraph state machine, not an open-ended autonomous loop. It has explicit entry/exit states, maximum steps, maximum tool calls, authorization inherited from the requester, source filtering, grounded QA, and a human-approval pause before approved outputs. No shell, network, database, or cloud tool is handed directly to a language model.

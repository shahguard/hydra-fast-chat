# HYDRA Context7 Integration (`core/integrations/context7_client.py`)

* **Purpose**: Optional live, versioned library documentation lookup via Upstash Context7 (`MIT` License).
* **Workflow**: Resolves `library_id` via `/api/v1/search`, fetches topic docs with `version` and `source_url` provenance, and returns `DocRetrievalResult`.
* **Graceful Fallback**: When `HYDRA_MODE=offline` or Context7 is unreachable, returns `fallback_used=True` without failing the agent loop. No paid API key is mandatory.

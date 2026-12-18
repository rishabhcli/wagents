# snowbank-core

Shared infrastructure for the three Snowbank products. It contains only cross-cutting concerns:

- `schemas` — provenance, data/inference status labels, run metadata, validation issues
- `config` — environment-driven settings; secrets are read lazily and never logged
- `sources` — the source gateway (live → cached → fixture → unavailable, always labelled)
- `inference` — Claude on Amazon Bedrock with discovery, retries, caching, recorded fixtures, schema validation and grounding checks
- `audit`, `logging`, `redaction` — replayable, redacted records
- `service`, `cli`, `http_api`, `agent` — one consistent CLI, local HTTP API and local uAgent for every product

Product logic (market normalisation, research math, portfolio construction) lives in the product packages.

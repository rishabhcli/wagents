# Secret-handling policy

Snowbank handles market data and research, never custody. The policy below is enforced in code and
in tests.

## What counts as a secret

AWS credentials and Bedrock API keys, data-provider keys (FRED, EIA, BEA, BLS, NOAA, Semantic Scholar,
Glasser, Agentverse), exchange API keys and secrets (1024EX testnet), agent seeds (uAgents identities are
derived from them, so they are private keys), passwords, session tokens and any wallet material.

## Rules

1. **Nothing secret is committed.** `.gitignore` excludes `.env`, `.env.*` (except `.env.example`),
   `*.seed`, `*.pem`, `*.key` and the `.snowbank/` runtime directory. `.env.example` contains placeholder
   names only.
2. **Secrets are read lazily and never stored on settings.** `Settings.secret(NAME)` returns a
   `SecretStr` from the environment or an env file at the moment an adapter needs it. Settings dumps,
   fingerprints, logs and audit records never contain secret values.
3. **Everything written is redacted first.** `snowbank_core.redaction` removes credential shapes (AWS
   access keys, bearer tokens, provider keys, PEM private keys), the values of secret-named keys
   (`api_key`, `token`, `secret`, `password`, `seed`, `signature`…), credential query parameters in URLs
   (`api_key`, `registrationkey`, `UserID`…) and the literal values of secret-looking environment
   variables. It runs on every log line, inference log record, audit record, provenance endpoint and
   error message.
4. **No private keys, seed phrases or wallet signing.** Snowbank never creates, imports or signs with a
   wallet key. Venues that require wallet signatures for orders (Riverbit `/exchange`) are simulated
   against their public testnet order books instead.
5. **Paper or testnet only.** PositionForge executes `paper` (simulated fills) or `testnet` (1024EX testnet,
   HMAC API key). There is no mainnet order path; a test asserts that order routes can reach only the
   testnet host.
6. **Agent seeds stay local.** Seeds are generated with `secrets.token_hex(32)` into
   `$SNOWBANK_HOME/agents/<name>.seed` with mode 0600, or read from `<PRODUCT>_AGENT_SEED`. Only the public
   agent address is printed.
7. **No spending.** Paid data endpoints (Glasser runs) stay disabled unless `SNOWBANK_GLASSER_ALLOW_RUNS=1`,
   and then each run carries a hard `max_charge` cap.

## Where to put keys

Prefer a profile or environment variables. For files, use a git-ignored `./.env` or
`~/.snowbank/secrets.env` (chmod 600); `SNOWBANK_ENV_FILE` can point at another file. Check what is
configured with `uv run snowbank secrets` (prints names and `configured`/`not set`, never values).

## If a secret leaks

Revoke it at the provider first, then remove it from history (`git filter-repo`), rotate dependent
credentials, and check `$SNOWBANK_HOME/logs` and `audit/` (they are redacted, but verify).

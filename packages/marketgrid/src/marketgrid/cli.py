"""``marketgrid`` command line (shared Snowbank verbs: run, ask, demo, serve, agent, call, chat, schema, health)."""

from __future__ import annotations

from snowbank_core.cli import build_cli

from marketgrid.service import MarketGridService

main = build_cli(MarketGridService, default_http_port=8101, default_agent_port=8001)

if __name__ == "__main__":
    raise SystemExit(main(None))

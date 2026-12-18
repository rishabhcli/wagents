# Convenience targets. Everything runs through uv; see README.md.
.PHONY: install lint types test test-live demo demo-live agents agents-stop verify discover

install:
	uv sync --all-packages --group dev

lint:
	uv run ruff format --check packages scripts
	uv run ruff check packages scripts

types:
	uv run mypy packages/snowbank-core/src packages/marketgrid/src packages/thesislab/src packages/positionforge/src

test:
	SNOWBANK_DATA_MODE=fixture SNOWBANK_INFERENCE_MODE=fixture uv run pytest -q

test-live:
	SNOWBANK_LIVE_TESTS=1 uv run pytest -q -m live

demo:
	scripts/demo_all.sh

demo-live:
	scripts/demo_all.sh --live

agents:
	scripts/start_agents.sh start

agents-stop:
	scripts/start_agents.sh stop

verify:
	scripts/verify_clean.sh

discover:
	uv run snowbank models discover --probe

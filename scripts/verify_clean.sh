#!/usr/bin/env bash
# Verify Snowbank from a clean checkout: fresh clone, fresh virtualenvs, full test suite, every
# documented offline demo, and one isolated install per product (proves independent installability).
#   scripts/verify_clean.sh [git-ref]      (default: current HEAD of origin/main)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REF="${1:-main}"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/snowbank-verify.XXXXXX")"
echo "verification workspace: $WORK"
git clone -q "$ROOT" "$WORK/repo"
cd "$WORK/repo"
git checkout -q "$REF"
export SNOWBANK_HOME="$WORK/home"
export SNOWBANK_DATA_MODE=fixture
export SNOWBANK_INFERENCE_MODE=fixture
unset SNOWBANK_ENV_FILE || true

echo "== workspace install (Python 3.13)"
uv sync --all-packages --group dev -q
echo "== lint and types"
uv run ruff check packages
uv run mypy packages/snowbank-core/src packages/marketgrid/src packages/thesislab/src packages/positionforge/src
echo "== full test suite"
uv run pytest -q
echo "== offline demos"
for p in marketgrid thesislab positionforge; do
  uv run "$p" demo --out "$WORK/demo/$p"
done

echo "== isolated per-product installs"
for p in marketgrid thesislab positionforge; do
  env_dir="$WORK/venv-$p"
  UV_PROJECT_ENVIRONMENT="$env_dir" uv sync --package "$p" -q
  others=$(UV_PROJECT_ENVIRONMENT="$env_dir" uv run --no-sync python -c "
import importlib.util as u
print(','.join(n for n in ('marketgrid','thesislab','positionforge') if n != '$p' and u.find_spec(n)))")
  if [[ -n "$others" ]]; then
    echo "  $p environment unexpectedly contains: $others" >&2
    exit 1
  fi
  UV_PROJECT_ENVIRONMENT="$env_dir" uv run --no-sync "$p" demo --out "$WORK/isolated/$p" >/dev/null
  echo "  $p: installs and runs alone"
done
echo "verification passed: $WORK"

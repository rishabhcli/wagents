#!/usr/bin/env bash
# Combined demo: runs MarketGrid, ThesisLab and PositionForge one after another as independent
# products. Each fetches its own data, runs its own inference and writes its own outputs; none reads
# another's results.
#   scripts/demo_all.sh            offline and deterministic (recorded fixtures + recorded model outputs)
#   scripts/demo_all.sh --live     live sources and live Bedrock inference (falls back honestly)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODE=(--data-mode fixture --inference-mode fixture)
LABEL="fixture"
if [[ "${1:-}" == "--live" ]]; then
  MODE=(--data-mode auto --inference-mode auto)
  LABEL="live"
fi
OUT="${SNOWBANK_HOME:-$ROOT/.snowbank}/demo-$LABEL"
cd "$ROOT"
for p in marketgrid thesislab positionforge; do
  echo "================ $p ($LABEL) ================"
  uv run "$p" "${MODE[@]}" demo --out "$OUT/$p"
  echo "outputs: $OUT/$p"
done
echo
echo "Every report lists its sources with live/cached/fixture/unavailable labels and every inference call."

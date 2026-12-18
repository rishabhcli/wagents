#!/usr/bin/env bash
# Start, stop or check the three Snowbank products locally: each gets its own HTTP API and its own
# uAgent (chat protocol + typed protocol). Nothing is registered or published.
#   scripts/start_agents.sh [start|stop|status]
# Environment: SNOWBANK_DATA_MODE / SNOWBANK_INFERENCE_MODE are passed through (e.g. fixture for offline).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOME_DIR="${SNOWBANK_HOME:-$ROOT/.snowbank}"
RUN="$HOME_DIR/run"
BIN="$ROOT/.venv/bin"
PRODUCTS=("marketgrid:8101:8001" "thesislab:8102:8002" "positionforge:8103:8003")
mkdir -p "$RUN"

if [[ ! -x "$BIN/marketgrid" ]]; then
  echo "run 'uv sync --all-packages' first" >&2
  exit 1
fi

start() {
  cd "$ROOT"
  for spec in "${PRODUCTS[@]}"; do
    IFS=: read -r p http agent <<<"$spec"
    # Start the servers directly (no wrapper subshell) so $! is the server's own PID and no
    # process keeps this script's stdout open.
    SNOWBANK_HOME="$HOME_DIR" nohup "$BIN/$p" serve --port "$http" >"$RUN/$p-http.log" 2>&1 </dev/null &
    echo $! >"$RUN/$p-http.pid"
    SNOWBANK_HOME="$HOME_DIR" nohup "$BIN/$p" agent --port "$agent" >"$RUN/$p-agent.log" 2>&1 </dev/null &
    echo $! >"$RUN/$p-agent.pid"
  done
  for spec in "${PRODUCTS[@]}"; do
    IFS=: read -r p http agent <<<"$spec"
    for _ in $(seq 1 60); do
      if curl -sf -m 2 "http://127.0.0.1:$http/health" >/dev/null && curl -sf -m 2 "http://127.0.0.1:$agent/health" >/dev/null; then
        break
      fi
      sleep 0.5
    done
  done
  status
  echo
  SNOWBANK_HOME="$HOME_DIR" "$BIN/snowbank" agents
}

stop() {
  for f in "$RUN"/*.pid; do
    [[ -e "$f" ]] || continue
    pid="$(cat "$f")"
    kill "$pid" 2>/dev/null || true
    rm -f "$f"
  done
  echo "stopped"
}

status() {
  for spec in "${PRODUCTS[@]}"; do
    IFS=: read -r p http agent <<<"$spec"
    h="down"; a="down"
    curl -sf -m 2 "http://127.0.0.1:$http/health" >/dev/null && h="up"
    curl -sf -m 2 "http://127.0.0.1:$agent/health" >/dev/null && a="up"
    printf "%-14s http %-5s %-4s  agent %-5s %-4s\n" "$p" "$http" "$h" "$agent" "$a"
  done
}

case "${1:-start}" in
  start) start ;;
  stop) stop ;;
  status) status ;;
  *) echo "usage: $0 [start|stop|status]" >&2; exit 2 ;;
esac

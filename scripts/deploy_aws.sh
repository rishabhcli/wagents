#!/usr/bin/env bash
# Deploy the checkout's tracked files to the Snowbank agent host, then restart and health-check
# the three agents. Only ssh/rsync to HOST; no AWS API calls. See deploy/aws/README.md.
#
#   scripts/deploy_aws.sh HOST [--bootstrap] [--secrets FILE [--with-bedrock-key]] [--no-restart]
#
#   HOST                an ssh destination, e.g. ubuntu@<public-dns> or an ~/.ssh/config alias
#   --bootstrap         first run: prepare the base system (deploy/aws/bootstrap.sh) before syncing
#   --secrets FILE      install data keys from FILE as /etc/snowbank/secrets.env (0600, snowbank).
#                       Only known data-key names are copied; AWS credentials and agent seeds never
#                       are (Bedrock uses the instance role; seeds are generated on the host).
#   --with-bedrock-key  also copy AWS_BEARER_TOKEN_BEDROCK (fallback when no instance role exists)
#   --no-restart        sync and install only
set -euo pipefail

usage() { sed -n '2,15p' "$0" >&2; exit 2; }
[[ $# -ge 1 ]] || usage
HOST="$1"
shift
BOOTSTRAP=false
RESTART=true
SECRETS=""
DATA_KEYS="FRED_API_KEY|EIA_API_KEY|BEA_API_KEY|BLS_API_KEY|NOAA_CDO_TOKEN|SEMANTIC_SCHOLAR_API_KEY|OPENALEX_API_KEY|GLASSER_API_KEY|AGENTVERSE_API_KEY|EX1024_TESTNET_API_KEY|EX1024_TESTNET_API_SECRET|ETH_RPC_URL"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --bootstrap) BOOTSTRAP=true ;;
    --no-restart) RESTART=false ;;
    --secrets) SECRETS="${2:?--secrets needs a file}"; shift ;;
    --with-bedrock-key) DATA_KEYS="${DATA_KEYS}|AWS_BEARER_TOKEN_BEDROCK" ;;
    *) usage ;;
  esac
  shift
done

ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
cd "$ROOT"
VERSION="$(git rev-parse --short=12 HEAD)"
[[ -z "$(git status --porcelain --untracked-files=no)" ]] || VERSION="${VERSION}-dirty"

if $BOOTSTRAP; then
  echo "== bootstrap ${HOST}"
  ssh "$HOST" 'sudo bash -s' <deploy/aws/bootstrap.sh
fi

# -- sync: tracked files only, never local state or secrets ---------------------------------------
LIST="$(mktemp)"
trap 'rm -f "$LIST"' EXIT
while IFS= read -r -d '' f; do
  case "$f" in
    *.env.example) ;;
    .env | .env.* | */.env | */.env.* | .snowbank/* | */.snowbank/* | *.seed | *secrets.env | *.pem | *.key) continue ;;
  esac
  [[ -f "$f" ]] && printf '%s\0' "$f"
done < <(git ls-files -z) >"$LIST"

echo "== sync $(tr -cd '\0' <"$LIST" | wc -c | tr -d ' ') files (${VERSION}) to ${HOST}:/opt/snowbank"
REMOTE_SRC="$(ssh "$HOST" 'rm -rf ~/snowbank-src && mkdir -p ~/snowbank-src && cd ~/snowbank-src && pwd')"
rsync -az --from0 --files-from="$LIST" ./ "${HOST}:${REMOTE_SRC}/"
ssh "$HOST" "sudo bash -s -- '${REMOTE_SRC}' '${VERSION}'" <<'EOF'
set -euo pipefail
src="$1"
version="$2"
if ! id -u snowbank >/dev/null 2>&1; then
  echo "host is not bootstrapped: rerun with --bootstrap" >&2
  exit 1
fi
rsync -a --delete --chown=snowbank:snowbank \
  --exclude=/.venv/ --exclude=/.snowbank/ --exclude='*.seed' --exclude=/.env \
  "${src}/" /opt/snowbank/
printf 'SNOWBANK_CODE_VERSION=%s\n' "${version}" >/etc/snowbank/code-version.env
chmod 0644 /etc/snowbank/code-version.env
bash /opt/snowbank/deploy/aws/bootstrap.sh
EOF

# -- secrets: data keys only, streamed over ssh (no temp file on either side) ---------------------
if [[ -n "$SECRETS" ]]; then
  filtered="$(grep -E "^(export[[:space:]]+)?(${DATA_KEYS})=" "$SECRETS" || true)"
  if [[ -z "$filtered" ]]; then
    echo "no known data keys in ${SECRETS}" >&2
    exit 1
  fi
  names="$(printf '%s\n' "$filtered" | sed -E 's/^(export[[:space:]]+)?([A-Za-z0-9_]+)=.*/\2/' | sort -u | tr '\n' ' ')"
  printf '%s\n' "$filtered" | ssh "$HOST" 'sudo sh -c "umask 077 && cat >/etc/snowbank/secrets.env.new && chown snowbank:snowbank /etc/snowbank/secrets.env.new && mv /etc/snowbank/secrets.env.new /etc/snowbank/secrets.env"'
  unset filtered
  echo "== secrets.env installed with: ${names}"
fi

# -- restart and health ---------------------------------------------------------------------------
if $RESTART; then
  echo "== restart and health check"
  ssh "$HOST" 'sudo bash -s' <<'EOF'
set -euo pipefail
fail=0
for p in marketgrid thesislab positionforge; do
  systemctl restart "snowbank-agent@${p}"
done
for p in marketgrid thesislab positionforge; do
  # shellcheck disable=SC1090
  port="$(. "/etc/snowbank/agent-${p}.env" && echo "${SNOWBANK_AGENT_PORT}")"
  body=""
  for _ in $(seq 1 90); do
    if body="$(curl -sf -m 3 "http://127.0.0.1:${port}/health")"; then
      break
    fi
    body=""
    sleep 1
  done
  if [[ -n "$body" ]]; then
    printf '%-14s up    %s\n' "$p" "$body"
  else
    printf '%-14s DOWN  see: journalctl -u snowbank-agent@%s -n 80\n' "$p" "$p"
    fail=1
  fi
done
exit "$fail"
EOF
fi
echo "== done. Next (once per agent identity): ssh ${HOST} snowbank-admin agents connect && ssh ${HOST} snowbank-admin agents profile"

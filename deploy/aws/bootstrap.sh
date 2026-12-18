#!/usr/bin/env bash
# Prepare an Ubuntu 24.04 host to run the three Snowbank agents. Run as root; safe to re-run.
#
#   First run, before any code is on the box:   ssh HOST 'sudo bash -s' < deploy/aws/bootstrap.sh
#   Every deploy (scripts/deploy_aws.sh does this): sudo /opt/snowbank/deploy/aws/bootstrap.sh
#   Or clone instead of rsync:   SNOWBANK_GIT_URL=https://... sudo -E bash deploy/aws/bootstrap.sh
#
# Installs git, rsync, curl and uv; a uv-managed Python 3.13; a 'snowbank' system user; then, once
# the repository is at /opt/snowbank: `uv sync --all-packages`, the systemd template and the
# snowbank-admin wrapper. Every step checks first, so it also runs on a box that was set up by hand
# (existing snowbank user, uv in /usr/local/bin, /opt/snowbank owned by another user). Layout:
#   /opt/snowbank            repository (owned by snowbank; read-only for the services)
#   /opt/snowbank-python     uv-managed CPython 3.13 (outside /home, so ProtectHome=true works)
#   /var/lib/snowbank        SNOWBANK_HOME: agent seeds, address book, caches, logs, audit (0700)
#   /etc/snowbank            snowbank.env (settings, 0600 root), secrets.env (data keys, 0600 snowbank),
#                            agent-<product>.env (port)
# Agent seeds are generated on this host on first start and never leave it. This script writes no
# secrets: secrets.env starts empty and scripts/deploy_aws.sh --secrets fills it.
set -euo pipefail

APP_DIR=/opt/snowbank
PY_DIR=/opt/snowbank-python
DATA_DIR=/var/lib/snowbank
ETC_DIR=/etc/snowbank
SVC_USER=snowbank
UV_VERSION="${UV_VERSION:-0.13.9}"
PYTHON_VERSION=3.13
# product:agent port (matches config/agents.toml and each product's default `agent --port`)
PRODUCTS=("marketgrid:8001" "thesislab:8002" "positionforge:8003")

# Run from / so tools invoked as the service user never read config (e.g. uv.toml) from the caller's cwd.
cd /

if [[ ${EUID} -ne 0 ]]; then
  echo "bootstrap.sh must run as root (sudo)" >&2
  exit 1
fi
# shellcheck disable=SC1091
. /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
  echo "warning: written for Ubuntu 24.04, found ${PRETTY_NAME:-unknown}" >&2
fi

# -- system packages and uv ----------------------------------------------------------------------
missing=()
for cmd in git rsync curl; do
  command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
done
if ((${#missing[@]})); then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get install -y -q --no-install-recommends ca-certificates "${missing[@]}"
fi
if [[ ! -x /usr/local/bin/uv ]]; then
  curl -LsSf "https://astral.sh/uv/${UV_VERSION}/install.sh" |
    env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh
fi

# -- user and directories ------------------------------------------------------------------------
if ! id -u "${SVC_USER}" >/dev/null 2>&1; then
  # home = SNOWBANK_HOME, so uv's cache and the agents' state live outside /home (ProtectHome=true)
  useradd --system --create-home --home-dir "${DATA_DIR}" --shell /usr/sbin/nologin "${SVC_USER}"
fi
install -d -o "${SVC_USER}" -g "${SVC_USER}" -m 0755 "${APP_DIR}" "${PY_DIR}"
install -d -o "${SVC_USER}" -g "${SVC_USER}" -m 0700 "${DATA_DIR}"
install -d -o root -g "${SVC_USER}" -m 0750 "${ETC_DIR}"
# The services only read the code, but `uv sync` runs as snowbank and writes .venv.
if [[ -n "$(find "${APP_DIR}" -maxdepth 2 ! -user "${SVC_USER}" -print -quit)" ]]; then
  chown -R "${SVC_USER}:${SVC_USER}" "${APP_DIR}"
fi

as_svc() { sudo -u "${SVC_USER}" -H env UV_PYTHON_INSTALL_DIR="${PY_DIR}" UV_PYTHON_PREFERENCE=only-managed "$@"; }

if ! as_svc /usr/local/bin/uv python find "${PYTHON_VERSION}" >/dev/null 2>&1; then
  as_svc /usr/local/bin/uv python install "${PYTHON_VERSION}"
fi

# -- configuration files (created once; never overwritten) ---------------------------------------
if [[ ! -f "${ETC_DIR}/snowbank.env" ]]; then
  umask 077
  cat >"${ETC_DIR}/snowbank.env" <<EOF
# Non-secret settings for the Snowbank agent units (systemd EnvironmentFile, read as root).
SNOWBANK_HOME=${DATA_DIR}
SNOWBANK_AGENT_MODE=mailbox
SNOWBANK_ENV_FILE=${ETC_DIR}/secrets.env
SNOWBANK_DATA_MODE=auto
SNOWBANK_INFERENCE_MODE=auto
SNOWBANK_LOG_LEVEL=INFO
# Bedrock credentials come from the EC2 instance role through the default AWS chain.
# No AWS keys belong in this file or in secrets.env.
SNOWBANK_BEDROCK_AUTH=default_chain
AWS_REGION=us-east-2
EOF
  umask 022
  chown root:root "${ETC_DIR}/snowbank.env"
  chmod 0600 "${ETC_DIR}/snowbank.env"
fi
if [[ ! -f "${ETC_DIR}/secrets.env" ]]; then
  install -o "${SVC_USER}" -g "${SVC_USER}" -m 0600 /dev/null "${ETC_DIR}/secrets.env"
fi
for spec in "${PRODUCTS[@]}"; do
  product="${spec%%:*}"
  port="${spec##*:}"
  # Keep any other per-agent settings (for example SNOWBANK_PUBLIC_ENDPOINT); only the port is managed here.
  extra="$(grep -v '^SNOWBANK_AGENT_PORT=' "${ETC_DIR}/agent-${product}.env" 2>/dev/null || true)"
  printf 'SNOWBANK_AGENT_PORT=%s\n' "${port}" >"${ETC_DIR}/agent-${product}.env"
  if [[ -n "${extra}" ]]; then
    printf '%s\n' "${extra}" >>"${ETC_DIR}/agent-${product}.env"
  fi
  chmod 0644 "${ETC_DIR}/agent-${product}.env"
done

# -- repository ------------------------------------------------------------------------------------
if [[ ! -f "${APP_DIR}/pyproject.toml" && -n "${SNOWBANK_GIT_URL:-}" ]]; then
  as_svc git clone --depth 1 "${SNOWBANK_GIT_URL}" "${APP_DIR}"
fi
if [[ ! -f "${APP_DIR}/pyproject.toml" ]]; then
  echo "base system ready; no code in ${APP_DIR} yet: run scripts/deploy_aws.sh HOST from your checkout"
  exit 0
fi

# A .venv built on another user's Python (e.g. under /home/ubuntu) is unusable by the services.
if [[ -e "${APP_DIR}/.venv" ]] && [[ "$(readlink -f "${APP_DIR}/.venv/bin/python" || true)" != "${PY_DIR}"/* ]]; then
  rm -rf "${APP_DIR}/.venv"
fi
as_svc bash -c "cd '${APP_DIR}' && /usr/local/bin/uv sync --all-packages --locked --python '${PYTHON_VERSION}'"

install -m 0644 "${APP_DIR}/deploy/aws/snowbank-agent@.service" /etc/systemd/system/snowbank-agent@.service
install -m 0755 "${APP_DIR}/deploy/aws/snowbank-admin" /usr/local/bin/snowbank-admin
systemctl daemon-reload
for spec in "${PRODUCTS[@]}"; do
  systemctl enable --quiet "snowbank-agent@${spec%%:*}.service"
done
echo "installed: uv $(/usr/local/bin/uv --version | awk '{print $2}'), Python ${PYTHON_VERSION}, units snowbank-agent@{marketgrid,thesislab,positionforge} (enabled)"

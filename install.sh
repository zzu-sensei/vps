#!/usr/bin/env bash
set -Eeuo pipefail

REPOSITORY="${VPS_REPOSITORY:-https://github.com/zzu-sensei/vps.git}"
BRANCH="${VPS_BRANCH:-main}"
INSTALL_DIR="${VPS_INSTALL_DIR:-/opt/stm32-power-platform}"
ENABLE_DEMO=false

log() { printf '\n\033[1;32m[STM32 Power]\033[0m %s\n' "$*"; }
fail() { printf '\n\033[1;31m[ERROR]\033[0m %s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'EOF'
Usage: sudo bash install.sh [options]

Options:
  --demo              Start the simulated STM32 data source
  --dir PATH          Install directory (default: /opt/stm32-power-platform)
  --branch NAME       Git branch (default: main)
  --help              Show this help

Environment overrides: VPS_REPOSITORY, VPS_INSTALL_DIR, VPS_BRANCH
EOF
}

while (($#)); do
  case "$1" in
    --demo) ENABLE_DEMO=true; shift ;;
    --dir)
      [[ $# -ge 2 ]] || fail "--dir requires a path"
      INSTALL_DIR="$2"; shift 2 ;;
    --branch)
      [[ $# -ge 2 ]] || fail "--branch requires a name"
      BRANCH="$2"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    *) fail "Unknown option: $1" ;;
  esac
done

[[ "${EUID}" -eq 0 ]] || fail "Run as root: sudo bash install.sh"
[[ -r /etc/os-release ]] || fail "Cannot identify the operating system"
# shellcheck disable=SC1091
. /etc/os-release
[[ "${ID:-}" == "ubuntu" ]] || fail "Only Ubuntu is currently supported"
case "${VERSION_ID:-}" in
  22.04|24.04|26.04) ;;
  *) log "Warning: Ubuntu ${VERSION_ID:-unknown} has not been tested" ;;
esac

export DEBIAN_FRONTEND=noninteractive

install_docker() {
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    log "Docker and Compose are already installed"
    systemctl enable --now docker >/dev/null
    return
  fi

  log "Installing Docker Engine from the official repository"
  apt-get update
  apt-get install -y ca-certificates curl git openssl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
    -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc

  local codename architecture
  codename="${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}"
  architecture="$(dpkg --print-architecture)"
  [[ -n "$codename" ]] || fail "Cannot identify the Ubuntu codename"

  cat >/etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${codename}
Components: stable
Architectures: ${architecture}
Signed-By: /etc/apt/keyrings/docker.asc
EOF

  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io \
    docker-buildx-plugin docker-compose-plugin
  systemctl enable --now docker
}

install_project() {
  log "Installing project into ${INSTALL_DIR}"
  install -d -m 0755 "$(dirname "$INSTALL_DIR")"

  if [[ -d "$INSTALL_DIR/.git" ]]; then
    git -C "$INSTALL_DIR" fetch origin "$BRANCH"
    git -C "$INSTALL_DIR" checkout "$BRANCH"
    git -C "$INSTALL_DIR" pull --ff-only origin "$BRANCH"
  elif [[ -e "$INSTALL_DIR" ]] && [[ -n "$(ls -A "$INSTALL_DIR" 2>/dev/null)" ]]; then
    fail "${INSTALL_DIR} exists and is not an empty Git checkout"
  else
    rm -rf "$INSTALL_DIR"
    git clone --branch "$BRANCH" --single-branch "$REPOSITORY" "$INSTALL_DIR"
  fi
}

create_environment() {
  local env_file="$INSTALL_DIR/.env"
  if [[ -s "$env_file" ]]; then
    chmod 600 "$env_file"
    log "Keeping the existing .env credentials"
    return
  fi

  log "Generating random database, MQTT, API and Grafana credentials"
  umask 077
  cat >"$env_file" <<EOF
POSTGRES_DB=iot
POSTGRES_USER=iot
POSTGRES_PASSWORD=$(openssl rand -hex 24)
MQTT_USERNAME=stm32
MQTT_PASSWORD=$(openssl rand -hex 24)
API_KEY=$(openssl rand -hex 24)
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=$(openssl rand -hex 18)
EOF
  chmod 600 "$env_file"
}

start_platform() {
  log "Validating and starting the platform"
  cd "$INSTALL_DIR"
  docker compose config --quiet
  docker compose up -d --build
  if [[ "$ENABLE_DEMO" == true ]]; then
    docker compose --profile demo up -d simulator
  fi

  log "Waiting for the API"
  local attempt
  for attempt in {1..30}; do
    curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1 && break
    sleep 2
  done
  curl -fsS http://127.0.0.1:8000/health >/dev/null \
    || fail "API unhealthy; run: cd ${INSTALL_DIR} && docker compose logs api"
}

print_summary() {
  local address
  address="$(hostname -I 2>/dev/null | awk '{print $1}')"
  [[ -n "$address" ]] || address="SERVER_IP"
  log "Deployment completed"
  printf '%s\n' \
    "Grafana:       http://${address}:3000" \
    "FastAPI docs:  http://${address}:8000/docs" \
    "MQTT broker:   ${address}:1883" \
    "Install path:  ${INSTALL_DIR}" \
    "" \
    "View credentials:" \
    "  grep -E '^(GRAFANA_|MQTT_|API_KEY)' ${INSTALL_DIR}/.env" \
    "" \
    "Container status:" \
    "  cd ${INSTALL_DIR} && docker compose --profile demo ps"
  if [[ "$ENABLE_DEMO" != true ]]; then
    printf '%s\n' "" "Start demo data later:" \
      "  cd ${INSTALL_DIR} && docker compose --profile demo up -d simulator"
  fi
}

install_docker
command -v git >/dev/null 2>&1 || apt-get install -y git openssl curl
install_project
create_environment
start_platform
print_summary


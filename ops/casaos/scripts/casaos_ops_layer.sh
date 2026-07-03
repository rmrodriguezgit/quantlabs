#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-preflight}"
QUANTLABS_ROOT="${QUANTLABS_ROOT:-/home/quantlab/quantlab-ai-capital}"
CASAOS_PUBLIC_PATH="${CASAOS_PUBLIC_PATH:-/ops/}"
CASAOS_UPSTREAM="${CASAOS_UPSTREAM:-http://127.0.0.1:8088}"

print_header() {
  printf '\n== %s ==\n' "$1"
}

require_root_for_install() {
  if [ "${EUID:-$(id -u)}" -ne 0 ]; then
    echo "Run install mode as root: sudo -E $0 install"
    exit 1
  fi
}

preflight() {
  print_header "QuantLabs CasaOS preflight"
  echo "QuantLabs root: $QUANTLABS_ROOT"
  echo "CasaOS public path: $CASAOS_PUBLIC_PATH"
  echo "CasaOS upstream expected by Nginx: $CASAOS_UPSTREAM"

  print_header "Host"
  uname -a || true

  print_header "Docker"
  if command -v docker >/dev/null 2>&1; then
    docker version --format 'Docker {{.Server.Version}}' || true
    docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' || true
  else
    echo "Docker is not installed or not in PATH."
  fi

  print_header "Ports"
  if command -v ss >/dev/null 2>&1; then
    ss -ltnp | grep -E ':(80|443|8080|8088)\b' || true
  elif command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(80|443|8080|8088)\b' || true
  else
    echo "No ss/lsof available to inspect ports."
  fi

  print_header "Nginx"
  if command -v nginx >/dev/null 2>&1; then
    nginx -t || true
  else
    echo "nginx command not available on host."
  fi

  print_header "CasaOS"
  if command -v casaos >/dev/null 2>&1; then
    casaos -v || true
  else
    echo "CasaOS is not installed."
  fi

  cat <<'NOTE'

Next decision:
- If port 80/443 is owned by Nginx, do not let CasaOS replace it.
- Keep Nginx public and proxy /ops/ to a local CasaOS upstream.
- Install only after you know which port CasaOS will use on this host.
NOTE
}

print_install_command() {
  cat <<'NOTE'
Official CasaOS install commands:

  curl -fsSL https://get.casaos.io | sudo bash

or

  wget -qO- https://get.casaos.io | sudo bash

For QuantLabs, run preflight first and protect /ops/ behind Nginx/Auth.
NOTE
}

install_casaos() {
  require_root_for_install

  if [ "${CONFIRM_CASAOS_INSTALL:-}" != "yes" ]; then
    cat <<'NOTE'
Refusing to install CasaOS without explicit confirmation.

Run:
  sudo CONFIRM_CASAOS_INSTALL=yes ./scripts/casaos_ops_layer.sh install

Important:
- CasaOS is a host-level install.
- Validate Nginx and occupied ports first.
- Do not expose CasaOS directly to the public Internet.
NOTE
    exit 2
  fi

  print_header "Installing CasaOS"
  curl -fsSL https://get.casaos.io | bash
}

case "$MODE" in
  preflight)
    preflight
    ;;
  print-install)
    print_install_command
    ;;
  install)
    install_casaos
    ;;
  *)
    echo "Usage: $0 [preflight|print-install|install]"
    exit 64
    ;;
esac

#!/usr/bin/env bash
# Automatisierte Installation auf einem Debian-basierten Proxmox-Image.
# Kopiert das aktuelle Repository, richtet ein Python-venv ein, erzeugt die
# Konfiguration und startet einen systemd-Dienst.

set -euo pipefail

SERVICE_NAME="unifialerts2mqtt"
SERVICE_USER="${SERVICE_NAME}"
INSTALL_DIR="/opt/${SERVICE_NAME}"
CONFIG_DIR="/etc/${SERVICE_NAME}"
CONFIG_PATH="${CONFIG_DIR}/config.yaml"
LOG_DIR="/var/log/${SERVICE_NAME}"
DEFAULT_LOG_FILE="${LOG_DIR}/alerts.log"
UNIT_FILE="/etc/systemd/system/${SERVICE_NAME}.service"

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

require_root() {
  if [[ "${EUID}" -ne 0 ]]; then
    echo "Bitte als root ausfuehren." >&2
    exit 1
  fi
}

require_debian() {
  if [[ ! -f /etc/os-release ]]; then
    echo "/etc/os-release nicht gefunden, kann Distribution nicht pruefen." >&2
    exit 1
  fi
  . /etc/os-release
  if [[ "${ID}" != "debian" && "${ID_LIKE:-}" != *"debian"* ]]; then
    echo "Dieses Skript ist fuer Debian (z. B. Proxmox LXC) ausgelegt." >&2
    exit 1
  fi
}

ensure_packages() {
  apt-get update
  apt-get install -y python3 python3-venv python3-pip rsync
}

prompt_value() {
  local __var_name="$1"
  local __prompt="$2"
  local __default="$3"
  local __input
  read -r -p "${__prompt} [${__default}]: " __input || true
  if [[ -z "${__input}" ]]; then
    printf -v "${__var_name}" '%s' "${__default}"
  else
    printf -v "${__var_name}" '%s' "${__input}"
  fi
}

create_user() {
  if ! id -u "${SERVICE_USER}" >/dev/null 2>&1; then
    useradd --system --home "${INSTALL_DIR}" --shell /usr/sbin/nologin "${SERVICE_USER}"
  fi
}

copy_project() {
  rm -rf "${INSTALL_DIR}"
  mkdir -p "${INSTALL_DIR}"
  rsync -a --delete --exclude '.venv' "${PROJECT_ROOT}/" "${INSTALL_DIR}/"
}

setup_venv() {
  python3 -m venv "${INSTALL_DIR}/.venv"
  "${INSTALL_DIR}/.venv/bin/pip" install --upgrade pip
  (cd "${INSTALL_DIR}" && "${INSTALL_DIR}/.venv/bin/pip" install .)
}

write_config() {
  mkdir -p "${CONFIG_DIR}"
  mkdir -p "${LOG_DIR}"
  export CONFIG_PATH LISTEN_HOST LISTEN_PORT LOG_FILE MQTT_HOST MQTT_PORT MQTT_USERNAME MQTT_PASSWORD MQTT_BASE_TOPIC
  python3 - <<'PY'
import os
from pathlib import Path

def yaml_str(value: str | None) -> str:
    if value is None:
        return "null"
    escaped = value.replace("'", "''")
    return f"'{escaped}'"

listen_host = os.environ["LISTEN_HOST"]
listen_port = int(os.environ["LISTEN_PORT"])
log_file = os.environ["LOG_FILE"]
mqtt_host = os.environ["MQTT_HOST"]
mqtt_port = int(os.environ["MQTT_PORT"])
mqtt_username = os.environ["MQTT_USERNAME"] or None
mqtt_password = os.environ["MQTT_PASSWORD"] or None
mqtt_base_topic = os.environ["MQTT_BASE_TOPIC"]

yaml_content = "\n".join(
    [
        "listen:",
        f"  host: {yaml_str(listen_host)}",
        f"  port: {listen_port}",
        "",
        f"log_file: {yaml_str(log_file)}",
        "",
        "mqtt:",
        f"  host: {yaml_str(mqtt_host)}",
        f"  port: {mqtt_port}",
        f"  username: {yaml_str(mqtt_username)}",
        f"  password: {yaml_str(mqtt_password)}",
        f"  base_topic: {yaml_str(mqtt_base_topic)}",
        "",
    ]
)

Path(os.environ["CONFIG_PATH"]).write_text(yaml_content, encoding="utf-8")
PY
}

create_service_unit() {
  cat <<'SERVICE' > "${UNIT_FILE}"
[Unit]
Description=UniFi Alerts Webhook zu MQTT Dienst
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${SERVICE_USER}
Group=${SERVICE_USER}
WorkingDirectory=${INSTALL_DIR}
ExecStart=${INSTALL_DIR}/.venv/bin/python -m unifialerts2mqtt --config ${CONFIG_PATH}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
SERVICE
}

configure_permissions() {
  chown -R "${SERVICE_USER}:${SERVICE_USER}" "${INSTALL_DIR}"
  chown -R "${SERVICE_USER}:${SERVICE_USER}" "${CONFIG_DIR}"
  chown -R "${SERVICE_USER}:${SERVICE_USER}" "${LOG_DIR}"
}

reload_service() {
  systemctl daemon-reload
  systemctl enable --now "${SERVICE_NAME}.service"
}

main() {
  require_root
  require_debian

  if [[ ! -f "${PROJECT_ROOT}/pyproject.toml" ]]; then
    echo "Bitte aus dem Repository-Root heraus ausfuehren." >&2
    exit 1
  fi

  ensure_packages
  create_user

  echo "--- Webhook Einstellungen ---"
  prompt_value LISTEN_HOST "Listen Host" "0.0.0.0"
  prompt_value LISTEN_PORT "Listen Port" "9000"
  prompt_value LOG_FILE "Pfad zur Logdatei" "${DEFAULT_LOG_FILE}"

  echo "--- MQTT Einstellungen ---"
  prompt_value MQTT_HOST "MQTT Host" "127.0.0.1"
  prompt_value MQTT_PORT "MQTT Port" "1883"
  prompt_value MQTT_USERNAME "MQTT Benutzername (leer fuer none)" ""
  prompt_value MQTT_PASSWORD "MQTT Passwort (leer fuer none)" ""
  prompt_value MQTT_BASE_TOPIC "MQTT Basistopic" "home/unifi/alerts"

  copy_project
  setup_venv
  write_config
  create_service_unit
  configure_permissions
  reload_service

  echo "Installation abgeschlossen. Status:"
  systemctl status "${SERVICE_NAME}.service" --no-pager
}

main "$@"

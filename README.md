# unifialerts2mqtt

Ein leichtgewichtiger Python-Dienst, der Unifi Alert Manager Webhooks entgegennimmt, die Rohdaten in eine Log-Datei schreibt und sie parallel als JSON an ein konfigurierbares MQTT-Topic mit dem Suffix `raw` weiterleitet. So lassen sich Unifi-Sicherheitsereignisse ohne zusaetzliche Komponenten direkt in Automatisierungssysteme (z. B. Proxmox-Skripte oder Home-Automation) einspeisen.

## Funktionsumfang
- HTTP POST-Endpunkt `/webhook`, der beliebiges UniFi Alert JSON akzeptiert
- Persistentes Logging der Originalpayloads in eine frei waehlbare Datei
- MQTT-Publikation auf `<base_topic>/raw` mit Hilfe von `paho-mqtt`
- Konfiguration via YAML-Datei und/oder Environment-Variablen
- Health-Endpoint `/healthz`, um die Konnektivitaet und Zieltopics zu pruefen

## Installation
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install .[dev]
```

## Konfiguration
Die Standardwerte koennen ueber eine YAML-Datei gesteuert werden. Eine Vorlage liegt als [`config.example.yaml`](config.example.yaml) bei:

```yaml
listen:
  host: 0.0.0.0
  port: 9000

log_file: ./logs/unifi-alerts.log

mqtt:
  host: mqtt.local
  port: 1883
  username: ""
  password: ""
  base_topic: home/unifi/alerts
```

Wichtige Felder:
- `listen.host` / `listen.port`: Adresse und Port des Webhook Servers
- `log_file`: Zielpfad fuer das JSON-Log (wird bei Bedarf angelegt)
- `mqtt.host` / `mqtt.port`: Brokeradresse inkl. Port
- `mqtt.username` / `mqtt.password`: optionale Authentifizierung
- `mqtt.base_topic`: Basis-Topic, das automatisch zu `<base_topic>/raw` erweitert wird

## Environment Overrides
Alle Werte lassen sich zusaetzlich ueber Umgebungsvariablen ueberschreiben. Prefix ist `UNIFI_ALERTS_`:

| Variable                      | Beschreibung                  |
|------------------------------|-------------------------------|
| `UNIFI_ALERTS_LISTEN_HOST`    | Host fuer den HTTP Server     |
| `UNIFI_ALERTS_LISTEN_PORT`    | Port fuer den HTTP Server     |
| `UNIFI_ALERTS_LOG_FILE`       | Pfad zur Logdatei             |
| `UNIFI_ALERTS_MQTT_HOST`      | MQTT Broker Host              |
| `UNIFI_ALERTS_MQTT_PORT`      | MQTT Broker Port              |
| `UNIFI_ALERTS_MQTT_USERNAME`  | MQTT Benutzername             |
| `UNIFI_ALERTS_MQTT_PASSWORD`  | MQTT Passwort                 |
| `UNIFI_ALERTS_MQTT_BASE_TOPIC`| MQTT Basistopic (Suffix `raw`)|

## Service starten
```bash
python -m unifialerts2mqtt --config config.yaml
```
Ohne vorhandene Datei `config.yaml` greifen die Standardwerte.

## Webhook testen
```bash
curl -X POST \
  http://localhost:9000/webhook \
  -H "Content-Type: application/json" \
  -d '{"source": "unifi", "event": "LAN_EXPERIENCE", "score": 92}'
```

Im Log erscheint der JSON-Payload, parallel wird er nach MQTT auf `<base_topic>/raw` veroeffentlicht.

## Entwicklung & Tests
Pytest-Coverage fuer die wichtigsten Komponenten ist vorbereitet.
```bash
pytest
```

## Proxmox-Installation (Debian Basis)
Auf einem frischen Debian- oder Proxmox-LXC-Image kann der Dienst komplett per Script eingerichtet werden:
```bash
sudo bash scripts/install_on_proxmox.sh
```
Das Skript fragt alle relevanten MQTT-/Webhook-Parameter ab, kopiert das Projekt nach `/opt/unifialerts2mqtt`, richtet ein Python-venv ein, schreibt `/etc/unifialerts2mqtt/config.yaml` und startet einen systemd-Dienst `unifialerts2mqtt.service`.
Statuspruefung:
```bash
sudo systemctl status unifialerts2mqtt
sudo journalctl -u unifialerts2mqtt -f
```

## Lizenz
Siehe [LICENSE](LICENSE).

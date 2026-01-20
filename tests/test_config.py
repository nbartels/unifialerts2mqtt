from __future__ import annotations

from pathlib import Path

import pytest

from unifialerts2mqtt.config import AppConfig


def test_app_config_reads_yaml_and_env(tmp_path, monkeypatch):
    config_file = tmp_path / "settings.yaml"
    config_file.write_text(
        """
listen:
  host: 127.0.0.1
  port: 8081
log_file: alerts.log
mqtt:
  host: broker.local
  port: 1884
  username: api
  password: secret
""",
        encoding="utf-8",
    )

    monkeypatch.setenv("UNIFI_ALERTS_MQTT_BASE_TOPIC", "alerts/home")

    config = AppConfig.load(config_file)

    assert config.listen.host == "127.0.0.1"
    assert config.listen.port == 8081
    assert config.log_file == (config_file.parent / "alerts.log").resolve()
    assert config.mqtt.host == "broker.local"
    assert config.mqtt.username == "api"
    assert config.mqtt.password == "secret"
    assert config.mqtt.base_topic == "alerts/home"
    assert config.mqtt.raw_topic == "alerts/home/raw"


@pytest.mark.parametrize(
    "base_topic,expected",
    [
        ("unifi/alerts", "unifi/alerts/raw"),
        ("unifi/alerts/", "unifi/alerts/raw"),
    ],
)
def test_raw_topic_trims_trailing_slash(tmp_path, base_topic, expected):
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        f"""
mqtt:
  host: localhost
  base_topic: {base_topic}
""",
        encoding="utf-8",
    )
    config = AppConfig.load(config_file)
    assert config.mqtt.raw_topic == expected

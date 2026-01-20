"""Application configuration handling."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable
import copy
import os

import yaml

ENV_PREFIX = "UNIFI_ALERTS_"
DEFAULT_CONFIG_PATH = Path("config.yaml")


class ConfigError(Exception):
    """Raised when the service configuration cannot be built."""


@dataclass(slots=True)
class ListenConfig:
    host: str = "0.0.0.0"
    port: int = 9000


@dataclass(slots=True)
class MQTTConfig:
    host: str = "localhost"
    port: int = 1883
    username: str | None = None
    password: str | None = None
    base_topic: str = "unifi/alerts"

    @property
    def raw_topic(self) -> str:
        base = self.base_topic.rstrip("/") or "unifi/alerts"
        return f"{base}/raw"


@dataclass(slots=True)
class AppConfig:
    listen: ListenConfig = field(default_factory=ListenConfig)
    log_file: Path = Path("logs/unifi-alerts.log")
    mqtt: MQTTConfig = field(default_factory=MQTTConfig)

    @classmethod
    def load(cls, path: Path | None = None) -> "AppConfig":
        """Load the configuration from YAML, defaults and environment."""

        source_path = path or DEFAULT_CONFIG_PATH
        data = _load_file(source_path)
        merged = _merge_dicts(DEFAULT_VALUES, data)
        merged = _apply_env_overrides(merged)

        listen = ListenConfig(**merged["listen"])
        log_file = _resolve_path(merged["log_file"], source_path)
        mqtt = MQTTConfig(**merged["mqtt"])

        return cls(listen=listen, log_file=log_file, mqtt=mqtt)


DEFAULT_VALUES: dict[str, Any] = {
    "listen": {"host": "0.0.0.0", "port": 9000},
    "log_file": "logs/unifi-alerts.log",
    "mqtt": {
        "host": "localhost",
        "port": 1883,
        "username": None,
        "password": None,
        "base_topic": "unifi/alerts",
    },
}


def _resolve_path(path_value: str | os.PathLike[str], source_path: Path) -> Path:
    resolved = Path(path_value).expanduser()
    if resolved.is_absolute():
        return resolved
    base_dir = source_path.parent if source_path else Path.cwd()
    return (base_dir / resolved).resolve()


def _load_file(path: Path) -> dict[str, Any]:
    if not path or not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as stream:
            loaded = yaml.safe_load(stream) or {}
            if not isinstance(loaded, dict):
                raise ConfigError(f"Configuration root must be a mapping in {path}")
            return loaded
    except OSError as exc:
        raise ConfigError(f"Could not read configuration file {path}: {exc}") from exc


def _merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge_dicts(result[key], value)
        else:
            result[key] = value
    return result


def _apply_env_overrides(config: dict[str, Any]) -> dict[str, Any]:
    env_map: tuple[tuple[str, str, Callable[[str], Any]], ...] = (
        ("LISTEN_HOST", "listen.host", str),
        ("LISTEN_PORT", "listen.port", int),
        ("LOG_FILE", "log_file", str),
        ("MQTT_HOST", "mqtt.host", str),
        ("MQTT_PORT", "mqtt.port", int),
        ("MQTT_USERNAME", "mqtt.username", _empty_as_none),
        ("MQTT_PASSWORD", "mqtt.password", _empty_as_none),
        ("MQTT_BASE_TOPIC", "mqtt.base_topic", str),
    )

    updated = copy.deepcopy(config)
    for env_key, path, caster in env_map:
        raw_value = os.getenv(f"{ENV_PREFIX}{env_key}")
        if raw_value is None:
            continue
        try:
            value = caster(raw_value)
        except ValueError as exc:
            raise ConfigError(
                f"Environment variable {ENV_PREFIX}{env_key} has invalid value: {raw_value!r}"
            ) from exc
        _set_by_path(updated, path, value)
    return updated


def _set_by_path(target: dict[str, Any], dotted_path: str, value: Any) -> None:
    parts = dotted_path.split(".")
    cursor: Any = target
    for key in parts[:-1]:
        if key not in cursor or not isinstance(cursor[key], dict):
            cursor[key] = {}
        cursor = cursor[key]
    cursor[parts[-1]] = value


def _empty_as_none(value: str) -> str | None:
    stripped = value.strip()
    return stripped or None

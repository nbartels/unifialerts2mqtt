"""MQTT helper that handles publishing alert payloads."""

from __future__ import annotations

import json
import logging
from threading import Event, Lock
from typing import Any

import paho.mqtt.client as mqtt

from .config import MQTTConfig


class MQTTPublisherError(RuntimeError):
    """Raised when an MQTT operation fails."""


class MQTTPublisher:
    def __init__(self, config: MQTTConfig) -> None:
        self._config = config
        self._client = mqtt.Client()
        self._logger = logging.getLogger("unifialerts2mqtt.mqtt")
        self._lock = Lock()
        self._connected = Event()
        self._started = False

        if config.username:
            self._client.username_pw_set(config.username, config.password)

        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            self._connected.clear()
            try:
                self._client.connect(self._config.host, self._config.port)
            except OSError as exc:  # pragma: no cover - network errors are runtime only
                raise MQTTPublisherError(
                    f"Could not connect to MQTT broker {self._config.host}:{self._config.port}"
                ) from exc
            self._client.loop_start()
            self._started = True

        if not self._connected.wait(timeout=5):
            self._logger.warning("MQTT connection not confirmed within 5 seconds")

    def stop(self) -> None:
        with self._lock:
            if not self._started:
                return
            self._client.loop_stop()
            self._client.disconnect()
            self._started = False
            self._connected.clear()

    def publish_raw(self, payload: dict[str, Any]) -> None:
        if not self._started:
            raise MQTTPublisherError("MQTT publisher is not running")

        try:
            message = json.dumps(payload, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise MQTTPublisherError("Webhook payload is not JSON serialisable") from exc

        info = self._client.publish(self._config.raw_topic, message, qos=0, retain=False)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise MQTTPublisherError(f"MQTT publish failed with result code {info.rc}")
        self._logger.debug("Published UniFi alert to %s", self._config.raw_topic)

    # ------------------------------------------------------------------
    def _on_connect(self, _client: mqtt.Client, _userdata, _flags, rc: int) -> None:
        if rc == mqtt.MQTT_ERR_SUCCESS:
            self._connected.set()
            self._logger.info(
                "Connected to MQTT broker %s:%s (topic %s)",
                self._config.host,
                self._config.port,
                self._config.raw_topic,
            )
        else:
            self._logger.error("MQTT connection failed with code %s", rc)

    def _on_disconnect(self, _client: mqtt.Client, _userdata, rc: int) -> None:
        self._connected.clear()
        if rc == mqtt.MQTT_ERR_SUCCESS:
            self._logger.info("Disconnected from MQTT broker")
        else:
            self._logger.warning("Unexpected MQTT disconnect (code %s)", rc)

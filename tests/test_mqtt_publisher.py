from __future__ import annotations

from unittest.mock import MagicMock

import paho.mqtt.client as mqtt
import pytest

from unifialerts2mqtt.config import MQTTConfig
from unifialerts2mqtt.mqtt_client import MQTTPublisher, MQTTPublisherError


def test_publish_raw_requires_start():
    publisher = MQTTPublisher(MQTTConfig())
    with pytest.raises(MQTTPublisherError):
        publisher.publish_raw({"msg": "hello"})


def test_publish_raw_raises_on_error(monkeypatch):
    publisher = MQTTPublisher(MQTTConfig())
    publisher._started = True  # bypass network start for unit test

    fake_info = MagicMock()
    fake_info.rc = mqtt.MQTT_ERR_NO_CONN

    monkeypatch.setattr(publisher._client, "publish", lambda *args, **kwargs: fake_info)

    with pytest.raises(MQTTPublisherError):
        publisher.publish_raw({"msg": "hello"})

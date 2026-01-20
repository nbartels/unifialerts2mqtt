"""FastAPI application that receives UniFi alerts and forwards them to MQTT."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import FastAPI, HTTPException, status

from . import __version__
from .config import AppConfig
from .mqtt_client import MQTTPublisher, MQTTPublisherError


def create_app(config: AppConfig) -> FastAPI:
    logger = logging.getLogger("unifialerts2mqtt.webhook")
    app = FastAPI(title="UniFi Alerts to MQTT", version=__version__)

    publisher = MQTTPublisher(config.mqtt)
    app.state.publisher = publisher
    app.state.config = config

    @app.on_event("startup")
    async def _startup() -> None:  # pragma: no cover - exercised at runtime
        logger.info(
            "Starting webhook listener on %s:%s targeting MQTT topic %s",
            config.listen.host,
            config.listen.port,
            config.mqtt.raw_topic,
        )
        publisher.start()

    @app.on_event("shutdown")
    async def _shutdown() -> None:  # pragma: no cover - exercised at runtime
        publisher.stop()

    @app.post("/webhook", status_code=status.HTTP_202_ACCEPTED)
    async def webhook(payload: dict[str, Any]) -> dict[str, str]:
        logger.info("Received UniFi alert payload: %s", _format_payload(payload))
        try:
            publisher.publish_raw(payload)
        except MQTTPublisherError as exc:
            logger.exception("Could not forward UniFi alert to MQTT")
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
        return {"status": "queued"}

    @app.get("/healthz", status_code=status.HTTP_200_OK)
    async def healthcheck() -> dict[str, Any]:
        return {
            "status": "ok",
            "mqtt": {
                "host": config.mqtt.host,
                "port": config.mqtt.port,
                "topic": config.mqtt.raw_topic,
            },
        }

    return app


def _format_payload(payload: dict[str, Any]) -> str:
    try:
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        return str(payload)

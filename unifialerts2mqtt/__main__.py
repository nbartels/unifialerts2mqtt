"""CLI entry point that starts the webhook server."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Sequence
import sys

import uvicorn

from .app import create_app
from .config import AppConfig, ConfigError, DEFAULT_CONFIG_PATH


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Forward UniFi alerts to MQTT via a webhook")
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to the YAML configuration file (default: config.yaml)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = AppConfig.load(args.config)
    except ConfigError as exc:  # pragma: no cover - CLI feedback only
        parser.error(str(exc))

    _configure_logging(config.log_file)
    app = create_app(config)

    server_config = uvicorn.Config(
        app,
        host=config.listen.host,
        port=config.listen.port,
        log_config=None,
    )
    server = uvicorn.Server(server_config)
    server.run()


def _configure_logging(log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    handlers = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding="utf-8"),
    ]
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )


if __name__ == "__main__":  # pragma: no cover
    main()

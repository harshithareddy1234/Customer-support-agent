"""File-based logging configuration for NovaCart."""

from __future__ import annotations

import logging
import time
from logging.handlers import RotatingFileHandler

from app.config import LOG_FILE_PATH, LOG_LEVEL


def get_file_logger(name: str) -> logging.Logger:
    """Return a named logger that writes to the shared NovaCart log file.

    The handler is added only once, which prevents duplicate lines when FastAPI
    reloads modules during local development.
    """

    LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(LOG_LEVEL)
    logger.propagate = False

    resolved_path = str(LOG_FILE_PATH.resolve())
    already_configured = any(
        isinstance(handler, RotatingFileHandler)
        and getattr(handler, "baseFilename", None) == resolved_path
        for handler in logger.handlers
    )
    if already_configured:
        return logger

    handler = RotatingFileHandler(
        LOG_FILE_PATH,
        maxBytes=2_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    formatter.converter = time.gmtime
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger

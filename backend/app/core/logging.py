"""Structured logging configuration for the FastAPI application."""

import logging
import sys

from app.core.config import settings


def configure_logging() -> logging.Logger:
    """Configure root/app logging once with a clean, parseable format."""
    level_name = settings.log_level.upper()
    level = getattr(logging, level_name, logging.INFO)

    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S%z",
            )
        )
        root.addHandler(handler)
    root.setLevel(level)

    logger = logging.getLogger("mpa")
    logger.setLevel(level)
    return logger


logger = configure_logging()

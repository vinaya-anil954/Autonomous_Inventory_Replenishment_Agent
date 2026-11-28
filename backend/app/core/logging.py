from __future__ import annotations

import logging

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
LOG_LEVEL = logging.INFO


def configure_logging() -> None:
    """Configure root logging for the application."""
    logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)


logger = logging.getLogger("app")

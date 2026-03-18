"""
Centralized logging with rotating file handlers and console output.
"""

import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler

import config

os.makedirs(config.LOG_DIR, exist_ok=True)

_LOG_FORMAT = "[%(asctime)s] %(levelname)s %(name)s: %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_file_handler: logging.Handler | None = None


def _get_file_handler() -> logging.Handler:
    global _file_handler
    if _file_handler is None:
        log_file = os.path.join(
            config.LOG_DIR,
            f"bot_{datetime.now().strftime('%Y%m%d')}.log",
        )
        _file_handler = RotatingFileHandler(
            log_file, maxBytes=5_000_000, backupCount=5, encoding="utf-8"
        )
        _file_handler.setFormatter(logging.Formatter(_LOG_FORMAT, _DATE_FORMAT))
    return _file_handler


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """Return a named logger with console + rotating-file handlers."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # already configured

    logger.setLevel(level)

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(_LOG_FORMAT, _DATE_FORMAT))
    logger.addHandler(console)

    logger.addHandler(_get_file_handler())
    return logger

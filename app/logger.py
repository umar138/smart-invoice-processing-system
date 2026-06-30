"""
logger.py
---------
Centralized, rotating, structured logging used across the whole system.
Separate log streams are kept for: general app activity, validation errors,
and export history, mirroring the "Activity Logs" requirement in the spec.
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import settings

_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def _make_handler(filename: str) -> RotatingFileHandler:
    path: Path = settings.LOG_DIR / filename
    handler = RotatingFileHandler(path, maxBytes=2_000_000, backupCount=5)
    handler.setFormatter(logging.Formatter(_FORMAT))
    return handler


def get_logger(name: str, filename: str = "app.log") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:  # avoid duplicate handlers on re-import
        return logger

    logger.setLevel(settings.LOG_LEVEL)

    file_handler = _make_handler(filename)
    file_handler.setLevel(settings.LOG_LEVEL)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(_FORMAT))
    console_handler.setLevel(logging.WARNING)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


# Dedicated loggers for specific activity streams
activity_logger = get_logger("invoice.activity", "activity.log")
validation_logger = get_logger("invoice.validation", "validation_errors.log")
export_logger = get_logger("invoice.export", "export_history.log")
processing_logger = get_logger("invoice.processing", "processing.log")

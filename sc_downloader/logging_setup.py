from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

from .config import config


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logger writing to console and to `logs/`.

    Creates the logs directory if it does not exist.
    """
    os.makedirs(config.logs_dir, exist_ok=True)

    logger = logging.getLogger()
    logger.setLevel(level)

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(ch)

    # Rotating file handler
    fh = RotatingFileHandler(os.path.join(config.logs_dir, "sc_downloader.log"), maxBytes=5_000_000, backupCount=3)
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(fh)

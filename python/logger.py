import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path


def _resolve_log_level(level: int | str) -> int:
    """Convert an integer or string log level into a valid logging level."""
    env_level = os.getenv("LOG_LEVEL")
    candidate = env_level if env_level else level
    if isinstance(candidate, int):
        return candidate
    return getattr(logging, str(candidate).upper(), logging.INFO)


def setup_logger(
    name: str,
    log_file: str | None = None,
    level: int | str = logging.INFO,
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 3,
) -> logging.Logger:
    """Set up a logger that writes to both console and a rotating log file."""
    resolved_level = _resolve_log_level(level)
    resolved_log_file = log_file or os.getenv("LOG_FILE") or "automation.log"

    logger = logging.getLogger(name)
    logger.setLevel(resolved_level)
    logger.propagate = False

    if logger.handlers:
        return logger

    log_path = Path(resolved_log_file)
    if log_path.parent and str(log_path.parent) not in ("", "."):
        log_path.parent.mkdir(parents=True, exist_ok=True)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(resolved_level)
    console_handler.setFormatter(
        logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    )

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(resolved_level)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger

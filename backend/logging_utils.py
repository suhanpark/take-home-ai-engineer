from __future__ import annotations

import logging
import os
from pathlib import Path


_CONFIGURED = False


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_log_path() -> Path:
    return _repo_root() / "logs" / "backend.log"


def configure_logging() -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return

    level_name = os.getenv("CLAIMS_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    log_path = Path(os.getenv("CLAIMS_LOG_FILE", str(default_log_path()))).expanduser()
    log_path.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.setLevel(level)

    if not any(isinstance(handler, logging.StreamHandler) for handler in root.handlers):
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(level)
        stream_handler.setFormatter(formatter)
        root.addHandler(stream_handler)

    file_handler_present = False
    for handler in root.handlers:
        if isinstance(handler, logging.FileHandler) and Path(handler.baseFilename) == log_path:
            file_handler_present = True
            handler.setLevel(level)
            handler.setFormatter(formatter)
            break
    if not file_handler_present:
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)

    logging.getLogger(__name__).info(
        "configured logging level=%s file=%s",
        level_name,
        log_path,
    )
    _CONFIGURED = True

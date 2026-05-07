from __future__ import annotations

import os
import sys

from loguru import logger

# Remove default handler
logger.remove()

# Console — INFO và trên
logger.add(
    sys.stderr,
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{line}</cyan> — "
        "<level>{message}</level>"
    ),
    level="INFO",
    colorize=True,
)

# File — DEBUG và trên, rotate theo ngày, giữ 30 ngày
_log_dir = os.path.join(os.path.dirname(__file__), "..", "..", "logs")
os.makedirs(_log_dir, exist_ok=True)

logger.add(
    os.path.join(_log_dir, "stocklens_{time:YYYY-MM-DD}.log"),
    rotation="00:00",       # rotate lúc nửa đêm
    retention="30 days",
    level="DEBUG",
    encoding="utf-8",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{line} — {message}",
)

__all__ = ["logger"]

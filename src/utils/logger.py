import sys
import io
from pathlib import Path

from loguru import logger


def setup_logger(log_dir: str = "logs") -> logger:
    """Configure loguru with console and rotating file handlers."""
    log_path = Path(log_dir)
    log_path.mkdir(exist_ok=True)

    # Fix Windows console encoding for emoji/Chinese chars
    if sys.stdout.encoding and sys.stdout.encoding.lower() in ("gbk", "gb2312"):
        sys.stdout = io.TextIOWrapper(
            sys.stdout.buffer, encoding="utf-8", errors="replace"
        )

    logger.remove()

    # Console output
    logger.add(
        sys.stdout,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
        level="INFO",
        enqueue=True,
    )

    # Rotating file output (UTF-8 for Chinese characters)
    logger.add(
        log_path / "boss_{time:YYYY-MM-DD}.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level="DEBUG",
        rotation="1 day",
        retention="30 days",
        encoding="utf-8",
        enqueue=True,
    )

    return logger

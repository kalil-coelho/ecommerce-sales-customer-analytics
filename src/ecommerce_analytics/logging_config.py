"""Logging estruturado sem caminhos pessoais ou dados sensíveis."""

from __future__ import annotations

import logging
from pathlib import Path


class RelativePathFilter(logging.Filter):
    """Remove o prefixo absoluto conhecido das mensagens."""

    def __init__(self, project_root: Path) -> None:
        super().__init__()
        self.project_root = str(project_root.resolve())

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = str(record.msg).replace(self.project_root, ".")
        return True


def configure_logging(project_root: Path, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger("ecommerce_analytics")
    logger.handlers.clear()
    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    stream = logging.StreamHandler()
    stream.setFormatter(formatter)
    stream.addFilter(RelativePathFilter(project_root))
    logger.addHandler(stream)
    log_dir = project_root / "outputs" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_dir / "pipeline.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(RelativePathFilter(project_root))
    logger.addHandler(file_handler)
    logger.propagate = False
    return logger

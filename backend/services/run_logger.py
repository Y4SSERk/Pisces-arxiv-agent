import logging
import os
from pathlib import Path

from utils.path_utils import get_data_dir

# Directory to store run logs
LOG_DIR = get_data_dir() / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

def get_run_logger(run_id: str) -> logging.Logger:
    """Return a logger that writes to a file specific to the given run_id.
    The logger writes to both stdout (via the existing StreamHandler) and to a file.
    """
    logger = logging.getLogger(f"run_{run_id}")
    if not logger.handlers:
        logger.setLevel(logging.DEBUG)
        # File handler for this run
        log_file = LOG_DIR / f"run_{run_id}.log"
        file_handler = logging.FileHandler(log_file, mode="a", encoding="utf-8")
        file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(file_handler)
        # Also ensure propagate to root logger (which has StreamHandler)
        logger.propagate = True
    return logger

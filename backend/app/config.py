"""Пути хранения и параметры учебного сервиса."""

import os
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(os.getenv("APP_DATA_DIR", "data")).resolve()
RESULT_DIR = DATA_DIR / "results"
DATABASE_URL = f"sqlite:///{(DATA_DIR / 'app.sqlite3').as_posix()}"
TOKEN_SECONDS = 3600
PROCESS_COUNT = 4


def utc_now() -> datetime:
    """Вернуть текущее UTC-время без смещения для хранения в SQLite."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

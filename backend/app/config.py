"""Konfigurasi backend SubQ Research (env + fallback .env; API key tidak pernah di-log)."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Loader .env minimal tanpa dependency."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")

APP_NAME = "subq-research-backend"
APP_VERSION = "0.1.0"

SUBQ_BASE_URL = os.environ.get("SUBQ_BASE_URL", "https://api.subq.ai/v1").rstrip("/")
DEFAULT_MODEL = os.environ.get("SUBQ_DEFAULT_MODEL", "subq-savant-1.4")
DEFAULT_REASONING_EFFORT = os.environ.get("SUBQ_DEFAULT_REASONING_EFFORT", "high")

DATA_DIR = Path(os.environ.get("SUBQ_RESEARCH_DATA_DIR", BASE_DIR / "data"))
DB_PATH = DATA_DIR / "research.db"

# Build frontend yang ikut disajikan backend kalau ada (npm run build di frontend/).
FRONTEND_DIST = Path(
    os.environ.get("SUBQ_RESEARCH_FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist")
)

# Harga resmi SubQ Savant (per 1M token), docs.subq.ai/using-the-api/models
PRICE_INPUT_PER_M = 0.05
PRICE_CACHED_INPUT_PER_M = 0.005
PRICE_OUTPUT_PER_M = 0.25

HTTP_CONNECT_TIMEOUT = 30.0
HTTP_WRITE_TIMEOUT = 30.0
# read timeout None: TTFT SubQ bisa 10-45 detik, jangan diputus.
HTTP_READ_TIMEOUT = None

"""Konfigurasi backend SubQ Research.

Nilai dibaca dari environment variable, dengan fallback ke file .env
di root backend. API key TIDAK pernah di-log.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Loader .env sederhana (tanpa dependency tambahan)."""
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

# Harga resmi SubQ Savant (per 1M token), docs.subq.ai/using-the-api/models
PRICE_INPUT_PER_M = 0.05
PRICE_CACHED_INPUT_PER_M = 0.005
PRICE_OUTPUT_PER_M = 0.25

# Batas aman untuk meneruskan stream ke klien.
HTTP_CONNECT_TIMEOUT = 30.0
HTTP_WRITE_TIMEOUT = 30.0
# read timeout None: request panjang (TTFT bisa 10-45 detik) tidak boleh diputus.
HTTP_READ_TIMEOUT = None

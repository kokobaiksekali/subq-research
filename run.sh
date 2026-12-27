#!/usr/bin/env bash
# Jalankan backend SubQ Research.
# Usage: ./run.sh [host] [port]   (default 127.0.0.1:8000)
set -euo pipefail
cd "$(dirname "$0")"
HOST="${1:-127.0.0.1}"
PORT="${2:-8000}"
exec .venv/bin/uvicorn app.main:app --host "$HOST" --port "$PORT"

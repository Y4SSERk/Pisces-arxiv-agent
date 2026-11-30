#!/usr/bin/env bash
# Azure App Service (Linux, Python) startup command:  bash startup.sh
set -e

# Persistent storage on App Service lives under /home
export DATA_DIR="${DATA_DIR:-/home/data}"
mkdir -p "$DATA_DIR"

# Apply database migrations, then start the API
python -m alembic upgrade head
exec python -m uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"

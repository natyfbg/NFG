#!/bin/sh
set -e

PORT="${PORT:-8000}"

echo "Starting NFG app on port ${PORT}..."

# Local Docker sets DEV_RELOAD=1: restart workers when Python files change (templates
# reload on their own). Render never sets it.
if [ "${DEV_RELOAD:-0}" = "1" ] && [ -z "${RENDER:-}" ]; then
  echo "Dev reload on: code changes are picked up automatically."
  exec gunicorn -w 2 -b "0.0.0.0:${PORT}" app:app --timeout 120 --reload
fi

# 3 workers x 8 threads: a request waiting on the database doesn't hold up everyone else
# (with one request per worker, three slow pages stopped the whole site, 2026-12-22).
exec gunicorn -w 3 --threads 8 -b "0.0.0.0:${PORT}" app:app --timeout 120

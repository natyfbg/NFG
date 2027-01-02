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
# --keep-alive: Render keeps its connections to us open and uses them again. gunicorn hung up
#   after 2 quiet seconds, and a request sent at that moment got an error page (2027-01-01:
#   152 of 900 in a test, none with this).
# --worker-tmp-dir: the workers' sign of life stays in memory instead of a slow disk.
# --max-requests: about once a day each worker starts fresh, one at a time.
exec gunicorn -w 3 --threads 8 -b "0.0.0.0:${PORT}" app:app --timeout 120 \
  --keep-alive 120 --worker-tmp-dir /dev/shm --max-requests 8000 --max-requests-jitter 2000

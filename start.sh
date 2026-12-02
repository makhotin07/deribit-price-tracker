#!/usr/bin/env bash
set -euo pipefail

python -m price_tracker.storage

children=()
shutdown() {
    trap - TERM INT
    kill -TERM "${children[@]}" 2>/dev/null || true
    wait "${children[@]}" 2>/dev/null || true
}
trap 'shutdown; exit 0' TERM INT
trap shutdown EXIT

python -m price_tracker.worker worker --loglevel=INFO --pool=solo --concurrency=1 &
children+=("$!")
python -m price_tracker.worker beat --loglevel=INFO --schedule=/tmp/celerybeat-schedule &
children+=("$!")
uvicorn price_tracker.api:create_app --factory --host 0.0.0.0 --port 8000 &
children+=("$!")

# A successful exit from a child is also unexpected while the service is running.
wait -n "${children[@]}"
exit 1

#!/usr/bin/env bash
# Verifies the running local Zammad (start it first: ./start_docker.sh).
#   - container health
#   - tests/test_zammad.py: the configuration, the app's API calls and the webhook
# Starts the test webhook receiver (profile "test") for the run.
set -euo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

echo "== Containers"
compose ps --format 'table {{.Service}}\t{{.State}}\t{{.Health}}'
unhealthy="$(compose ps --format '{{.Service}} {{.State}} {{.Health}}' | grep -v ' running' | grep -v '^zammad-init ' || true)"
if [ -n "$unhealthy" ]; then
  echo "Not running: $unhealthy" >&2
  exit 1
fi

echo "== Webhook receiver"
compose --profile test up -d --force-recreate webhook-receiver >/dev/null
wait_for_url "http://localhost:${RECEIVER_HOST_PORT:-8091}/health" 60

echo "== Tests"
ZAMMAD_LOCAL_URL="$ZAMMAD_LOCAL_URL" RECEIVER_LOCAL_URL="http://localhost:${RECEIVER_HOST_PORT:-8091}" \
  python3 -I "$ZD_DIR/tests/test_zammad.py"

#!/usr/bin/env bash
# Starts the local Zammad help desk, waits for it, then seeds and configures it.
#   ./start_docker.sh             build, start, wait, seed (idempotent)
#   ./start_docker.sh --no-seed   only start
# The first start takes a few minutes (database migrations and the search index).
set -euo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

seed=true
[ "${1:-}" = "--no-seed" ] && seed=false

if [ "${CMP_JOIN_APP_NETWORK:-false}" = "true" ] && ! docker network inspect "$CMP_APP_NETWORK" >/dev/null 2>&1; then
  echo "Network $CMP_APP_NETWORK not found: start the app's stack first, or set CMP_JOIN_APP_NETWORK=false" >&2
  exit 1
fi

echo "== Building and starting (project ${COMPOSE_PROJECT_NAME})"
compose build zammad-init
compose up -d

echo "== Waiting for zammad-init (migrations) to finish"
start=$SECONDS
while :; do
  cid="$(compose ps -a -q zammad-init)"
  state="$(docker inspect -f '{{.State.Status}} {{.State.ExitCode}}' "$cid" 2>/dev/null || echo 'unknown 0')"
  case "$state" in
    "exited 0") break ;;
    "exited "*) echo "   zammad-init failed ($state); retrying (restart: on-failure)..." ;;
  esac
  if (( SECONDS - start > 900 )); then
    echo "zammad-init did not finish in 15 minutes; see: docker compose logs zammad-init" >&2
    exit 1
  fi
  sleep 5
done

echo "== Waiting for $ZAMMAD_LOCAL_URL"
wait_for_url "$ZAMMAD_LOCAL_URL/" 600
echo "   Zammad is up"

if $seed; then
  "$ZD_DIR/seed/seed.sh"
fi

compose ps
echo "Done. Verify with ./tests/run_tests.sh"

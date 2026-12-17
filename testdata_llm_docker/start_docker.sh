#!/usr/bin/env bash
# Start the local test-data model and its API (testdata-ollama + testdata-api), and wait until it is ready.
#
#   ./start_docker.sh               # build and start; pull the model the first time (18.6 GB); wait for /health ready
#   ./start_docker.sh --no-pull     # never pull the model (fails if it is not in /srv/models/ollama yet)
#   ./start_docker.sh --no-wait     # start and return without waiting
#   TESTDATA_MODEL=gpt-oss:120b ./start_docker.sh     # another model (any Ollama tag); it is pulled the first time
#
# The API is on http://127.0.0.1:8195 (docs: /docs). Stop it with ./stop_docker.sh.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export TESTDATA_MODEL="${TESTDATA_MODEL:-qwen3:30b-a3b-instruct-2507-q4_K_M}"
API_URL="${TESTDATA_API:-http://127.0.0.1:8195}"
WAIT_SECONDS="${WAIT_SECONDS:-900}"
pull=1 wait=1
for arg in "$@"; do
  case "$arg" in
    --no-pull) pull=0 ;;
    --no-wait) wait=0 ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done
command -v docker >/dev/null || { echo "docker is not installed or not on the PATH" >&2; exit 1; }
# Support both Docker Compose V2 ('docker compose') and V1 ('docker-compose')
if docker compose version >/dev/null 2>&1; then COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then COMPOSE=(docker-compose)
else echo "Error: Docker Compose is not installed or not in PATH." >&2; exit 1; fi

# The shared model folder /srv/models (as ../gpt-oss-120b, ../ai-cpu-stack). Created here so it belongs to you,
# not to root (Docker would create it as root). Set MODELS_DIR for another folder.
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/ollama"
export MODELS_DIR
echo "==> starting the containers (model: $TESTDATA_MODEL)"
"${COMPOSE[@]}" up -d --build

if docker exec testdata-ollama ollama list 2>/dev/null | awk 'NR > 1 { print $1 }' | grep -qxF "$TESTDATA_MODEL"; then
  echo "==> $TESTDATA_MODEL is in $MODELS_DIR/ollama"
elif [[ $pull == 1 ]]; then
  echo "==> pulling $TESTDATA_MODEL (first time only, into $MODELS_DIR/ollama)"
  docker exec testdata-ollama ollama pull "$TESTDATA_MODEL"
else
  echo "$TESTDATA_MODEL is not in $MODELS_DIR/ollama; run without --no-pull" >&2; exit 1
fi

[[ $wait == 1 ]] || { echo "==> started; check $API_URL/health"; exit 0; }
echo "==> waiting for $API_URL/health (up to ${WAIT_SECONDS}s)"
end=$((SECONDS + WAIT_SECONDS))
while (( SECONDS < end )); do
  health=$(curl -fsS --max-time 10 "$API_URL/health" 2>/dev/null || true)
  if [[ "$health" == *'"ready":true'* ]]; then echo "==> ready: $health"; echo "API: $API_URL   docs: $API_URL/docs"; exit 0; fi
  sleep 5
done
echo "the service is not ready after ${WAIT_SECONDS}s: ${health:-no answer}; see: docker logs testdata-api" >&2
exit 1

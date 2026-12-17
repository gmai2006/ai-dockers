#!/usr/bin/env bash
# Start the local narration model and its service (narration-ollama + narration-api), and wait until it is ready.
#
#   ./start_docker.sh               # build and start; pull the model the first time (15 GB); wait for /health ready
#   ./start_docker.sh --no-pull     # never pull the model (fails if it is not in /srv/models/ollama yet)
#   ./start_docker.sh --no-wait     # start and return without waiting for the model to be ready
#   TEST_CASES=/path/to/app/test-cases ./start_docker.sh   # optional: lets POST /narrate {"case_id": ...} read that folder
#
# It needs about 16 GB of free memory while it runs. Stop it with ./stop_docker.sh.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
COMPOSE="$HERE/docker-compose-narration.yml"
MODEL="${NARRATION_MODEL:-mistral-small3.2:24b}"
API_URL="${NARRATION_API:-http://127.0.0.1:8190}"
WAIT_SECONDS="${WAIT_SECONDS:-600}"             # the first load of the model takes about 3 minutes
pull=1 wait=1
for arg in "$@"; do
  case "$arg" in
    --no-pull) pull=0 ;;
    --no-wait) wait=0 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done
command -v docker >/dev/null || { echo "docker is not installed or not on the PATH" >&2; exit 1; }

# The shared model folder /srv/models (as ../gpt-oss-120b, ../ai-cpu-stack). Created here so it belongs to you,
# not to root (Docker would create it as root). Set MODELS_DIR for another folder.
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/ollama"
export MODELS_DIR
echo "==> starting the containers ($COMPOSE)"
docker compose -f "$COMPOSE" up -d --build

if docker exec narration-ollama ollama list 2>/dev/null | awk 'NR > 1 { print $1 }' | grep -qxF "$MODEL"; then
  echo "==> $MODEL is in $MODELS_DIR/ollama"
elif [[ $pull == 1 ]]; then
  echo "==> pulling $MODEL (first time only: about 15 GB into $MODELS_DIR/ollama)"
  docker exec narration-ollama ollama pull "$MODEL"
else
  echo "$MODEL is not in $MODELS_DIR/ollama; run without --no-pull" >&2; exit 1
fi

[[ $wait == 1 ]] || { echo "==> started; check $API_URL/health"; exit 0; }
echo "==> waiting for $API_URL/health (up to ${WAIT_SECONDS}s)"
end=$((SECONDS + WAIT_SECONDS))
while (( SECONDS < end )); do
  health=$(curl -fsS --max-time 10 "$API_URL/health" 2>/dev/null || true)
  if [[ "$health" == *'"ready":true'* ]]; then echo "==> ready: $health"; exit 0; fi
  sleep 5
done
echo "the service is not ready after ${WAIT_SECONDS}s: ${health:-no answer}; see: docker logs narration-api" >&2
exit 1

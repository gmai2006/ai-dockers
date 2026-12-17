#!/usr/bin/env bash
# Builds and starts the vision stack (vision-gateway + vision-ollama). The first start pulls the
# vision model (VISION_MODEL, default qwen2.5vl:3b, about 3.2 GB) into the shared /srv/models/ollama.
#   ./start_vision.sh            start and wait until the model is pulled
#   VISION_MODEL=gemma3:4b ./start_vision.sh   another Ollama vision model
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
# The shared model folder /srv/models (as ../gpt-oss-120b, ../ai-cpu-stack). Created here so it belongs to you,
# not to root (Docker would create it as root). Set MODELS_DIR for another folder.
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/ollama"
export MODELS_DIR
url=${VISION_URL:-http://localhost:10010}
wait=${VISION_WAIT:-1800}

echo "Building and starting the vision stack..."
docker compose -f docker-compose.yml up -d --build

echo "Waiting for the gateway and the model (the first start downloads it; up to ${wait}s)..."
deadline=$((SECONDS + wait))
until curl -fsS -m 5 "$url/health" 2>/dev/null | grep -q '"model_ready":true'; do
  if (( SECONDS >= deadline )); then
    echo "Not ready after ${wait}s. Last lines of vision-ollama:" >&2
    docker logs --tail 10 vision-ollama >&2 || true
    exit 1
  fi
  sleep 5
done
curl -fsS "$url/health"; echo
echo "Vision stack is up."
echo " - Gateway API: $url   (other containers: http://vision-gateway:8080)"
echo " - Swagger Docs: $url/docs"

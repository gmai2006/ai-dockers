#!/usr/bin/env bash
# Start the local Qwen3-Coder-Next server (llama.cpp, OpenAI-compatible API).
#   ./start_docker.sh            CPU (default)
#   ./start_docker.sh --gpu      NVIDIA GPU offload (needs the NVIDIA Container Toolkit)
#   ./start_docker.sh --no-wait  return immediately instead of waiting for the model to load
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

GPU=0
WAIT=1
for arg in "$@"; do
  case "$arg" in
    --gpu) GPU=1 ;;
    --no-wait) WAIT=0 ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

[[ -f .env ]] || { cp .env.example .env; echo "Created .env from .env.example"; }
set -a; source .env; set +a
MODEL_DIR="${MODEL_DIR:-$HOME/models/qwen3-coder-next/Qwen3-Coder-Next-Q4_K_M}"
MODEL_FILE="${MODEL_FILE:-Qwen3-Coder-Next-Q4_K_M-00001-of-00004.gguf}"
[[ -f "$MODEL_DIR/$MODEL_FILE" ]] || { echo "ERROR: model not found: $MODEL_DIR/$MODEL_FILE" >&2; exit 1; }
PORT="${QWEN_PORT:-8095}"

COMPOSE=(docker compose -f docker-compose.yml)
if [[ $GPU -eq 1 ]]; then
  if ! docker info 2>/dev/null | grep -q -i nvidia; then
    echo "ERROR: Docker has no 'nvidia' runtime. Install the NVIDIA Container Toolkit or run without --gpu." >&2
    exit 1
  fi
  COMPOSE+=(-f docker-compose.gpu.yml)
fi

echo "Building and starting qwen3-coder ($([[ $GPU -eq 1 ]] && echo GPU || echo CPU))..."
"${COMPOSE[@]}" up -d --build

echo "API:     http://localhost:${PORT}/v1   (model: ${MODEL_ALIAS:-qwen3-coder-next})"
echo "Web UI:  http://localhost:${PORT}/"
echo "Logs:    docker logs -f qwen3-coder"

[[ $WAIT -eq 1 ]] || exit 0

echo "Waiting for the model to be ready (loading ~48 GB of weights)..."
start=$(date +%s)
until curl -fsS "http://localhost:${PORT}/health" >/dev/null 2>&1; do
  if ! docker ps --format '{{.Names}}' | grep -qx qwen3-coder; then
    echo "ERROR: container stopped. Last log lines:" >&2
    docker logs --tail 40 qwen3-coder >&2 || true
    exit 1
  fi
  sleep 10
  elapsed=$(( $(date +%s) - start ))
  (( elapsed % 60 < 10 )) && echo "  ...still loading (${elapsed}s): $(docker logs --tail 1 qwen3-coder 2>&1 | cut -c1-120)"
done
echo "Ready after $(( $(date +%s) - start ))s."

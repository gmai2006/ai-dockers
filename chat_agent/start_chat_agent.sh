#!/usr/bin/env bash
# Usage: ./start_chat_agent.sh [--cpu]   (GPU is used for the LLM when nvidia-smi works, unless --cpu)
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
# The shared model folder /srv/models (as ../gpt-oss-120b, ../ai-cpu-stack). Created here so it belongs to you,
# not to root (Docker would create it as root). Set MODELS_DIR for another folder.
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/ollama" "$MODELS_DIR/huggingface/hub"
export MODELS_DIR

[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example"; }

FILES=(-f docker-compose.yml)
if [ "${1:-}" != "--cpu" ] && command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
  FILES+=(-f docker-compose.gpu.yml)
  echo "NVIDIA GPU detected: the LLM runs on the GPU."
else
  echo "No GPU (or --cpu): the LLM runs on the CPU."
fi

echo "Building and starting the chat agent stack..."
docker compose "${FILES[@]}" up -d --build

echo "Chat agent stack is starting (the first start pulls the models, which takes a while)."
echo " - Chat API:     http://localhost:${CHAT_AGENT_PORT:-10100}"
echo " - Swagger Docs: http://localhost:${CHAT_AGENT_PORT:-10100}/docs"
echo " - From other containers on loveland-shared: http://chat-agent:8080"
echo " - Test console: ./start_client.sh  (http://localhost:3100)"

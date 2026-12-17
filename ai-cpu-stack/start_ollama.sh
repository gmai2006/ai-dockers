#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# The shared model folder (as ../gpt-oss-120b): Ollama models in /srv/models/ollama, Whisper in
# /srv/models/huggingface/hub. Created here so it belongs to you, not to root (Docker would create it as root).
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/ollama" "$MODELS_DIR/huggingface/hub"
export MODELS_DIR

echo "Building and starting Ollama API backend services..."
docker compose -f docker-compose.yml up -d --build

echo "Ollama API stack is starting."
echo " - Gateway API: http://localhost:10000"
echo " - Swagger Docs: http://localhost:10000/docs"
echo " - Models: $MODELS_DIR/ollama (LLM_MODEL ${LLM_MODEL:-qwen2.5:7b}), $MODELS_DIR/huggingface/hub (Whisper)"

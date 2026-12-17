#!/usr/bin/env bash
set -euo pipefail

# Navigate to the directory where this script lives
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# The shared model folder /srv/models (as ../gpt-oss-120b, ../ai-cpu-stack). Created here so it belongs to you,
# not to root (Docker would create it as root). Set MODELS_DIR for another folder.
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/huggingface/hub"
export MODELS_DIR

echo "Building and deploying OCRia-nano-1 container..."
docker compose up -d --build

echo ""
echo "Container deployed successfully."
echo "API Endpoint: http://localhost:11000/ocr"
echo "Health Check: http://localhost:11000/health"
echo "View logs:    docker compose logs -f"

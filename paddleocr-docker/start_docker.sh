#!/usr/bin/env bash
set -euo pipefail

# Navigate to the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
# The shared model folder /srv/models (as ../gpt-oss-120b, ../ai-cpu-stack). Created here so it belongs to you,
# not to root (Docker would create it as root). Set MODELS_DIR for another folder.
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/paddleocr"
export MODELS_DIR

FILES=(-f docker-compose.yml)
if [[ "${1:-}" == "--gpu" ]]; then
    FILES+=(-f docker-compose.gpu.yml)
    echo "GPU mode enabled (requires x86_64 + NVIDIA Container Toolkit)."
fi

# Support both Docker Compose V2 ('docker compose') and V1 ('docker-compose')
if docker compose version >/dev/null 2>&1; then
    COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE=(docker-compose)
else
    echo "Error: Docker Compose is not installed or not in PATH." >&2
    exit 1
fi

echo "Building and starting PaddleOCR container..."
"${COMPOSE[@]}" "${FILES[@]}" up -d --build

PORT="${OCR_PORT:-11001}"
echo ""
echo "PaddleOCR is starting (first start downloads models, ~1-2 min)."
echo "API docs:     http://localhost:${PORT}/docs"
echo "OCR endpoint: http://localhost:${PORT}/ocr"
echo "Health check: http://localhost:${PORT}/health"
echo "View logs:    docker logs -f paddleocr"

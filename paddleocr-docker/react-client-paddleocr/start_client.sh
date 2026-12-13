#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

NETWORK="${PADDLEOCR_NETWORK:-paddleocr-docker_default}"

# Ensure the backend network exists before starting the client
if ! docker network inspect "$NETWORK" >/dev/null 2>&1; then
  echo "Error: Docker network '$NETWORK' not found."
  echo "Please run ../start_docker.sh first so the PaddleOCR container creates the network."
  exit 1
fi

echo "Building and starting PaddleOCR React test client..."
docker compose -f docker-compose.client.yml up -d --build

echo "PaddleOCR test client is running at http://localhost:${CLIENT_PORT:-3001}"

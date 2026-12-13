#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Building and starting Ollama API backend services..."
docker compose -f docker-compose.yml up -d --build

echo "Ollama API stack is starting."
echo " - Gateway API: http://localhost:10000"
echo " - Swagger Docs: http://localhost:10000/docs"

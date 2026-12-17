#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Stopping the vision stack (the model stays in /srv/models/ollama)..."
docker compose -f docker-compose.yml down

echo "Vision stack stopped."

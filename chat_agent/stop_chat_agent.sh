#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
echo "Stopping chat agent stack..."
docker compose -f docker-compose.yml -f docker-compose.gpu.yml down
echo "Chat agent stack stopped (model volumes are kept)."

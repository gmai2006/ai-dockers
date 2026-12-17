#!/usr/bin/env bash
# Stop the local Qwen3-Coder server.
#   ./stop_docker.sh          stop and remove the container (the model files in /srv/models are never touched)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

[[ -f .env ]] && { set -a; source .env; set +a; }

echo "Stopping qwen3-coder..."
docker compose -f docker-compose.yml down
echo "Container stopped."

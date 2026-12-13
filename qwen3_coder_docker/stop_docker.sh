#!/usr/bin/env bash
# Stop the local Qwen3-Coder server.
#   ./stop_docker.sh          stop and remove the container (the downloaded model is kept)
#   ./stop_docker.sh --purge  also delete the model volume (next start downloads ~19 GB again)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

[[ -f .env ]] && { set -a; source .env; set +a; }

echo "Stopping qwen3-coder..."
if [[ "${1:-}" == "--purge" ]]; then
  docker compose -f docker-compose.yml down --volumes
  echo "Container and model volume (qwen3_coder_models) removed."
else
  docker compose -f docker-compose.yml down
  echo "Container stopped. Model volume qwen3_coder_models kept."
fi

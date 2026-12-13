#!/usr/bin/env bash
set -euo pipefail

# Navigate to the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Stopping Dockhand container..."

# Support both Docker Compose V2 ('docker compose') and V1 ('docker-compose')
if docker compose version >/dev/null 2>&1; then
    docker compose down
elif command -v docker-compose >/dev/null 2>&1; then
    docker-compose down
else
    echo "Error: Docker Compose is not installed or not in PATH." >&2
    exit 1
fi

echo "Dockhand container stopped and removed (persistent data volume 'dockhand_data' is preserved)."

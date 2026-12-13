#!/usr/bin/env bash
set -euo pipefail

# Navigate to the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Building and starting Dockhand container..."

# Support both Docker Compose V2 ('docker compose') and V1 ('docker-compose')
if docker compose version >/dev/null 2>&1; then
    docker compose up -d --build
elif command -v docker-compose >/dev/null 2>&1; then
    docker-compose up -d --build
else
    echo "Error: Docker Compose is not installed or not in PATH." >&2
    exit 1
fi

echo ""
echo "Dockhand is up and running!"
echo "Access the web UI at: http://localhost:3000"
echo "Reminder: Go to Settings > Authentication immediately to set up your admin account."

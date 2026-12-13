#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Starting Glances Docker container..."

if docker compose version >/dev/null 2>&1; then
    docker compose up -d --build
elif command -v docker-compose >/dev/null 2>&1; then
    docker-compose up -d --build
else
    echo "Error: Neither 'docker compose' nor 'docker-compose' is installed." >&2
    exit 1
fi

echo "Glances is running! Access the web UI at: http://localhost:61208"

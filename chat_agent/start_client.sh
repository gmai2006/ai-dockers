#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
if ! docker network inspect loveland-shared >/dev/null 2>&1; then
  echo "Error: Docker network 'loveland-shared' not found. Run ./start_chat_agent.sh first."
  exit 1
fi
echo "Building and starting the React test client..."
docker compose -f docker-compose.client.yml up -d --build
echo "Chat test console is running at http://localhost:3100"

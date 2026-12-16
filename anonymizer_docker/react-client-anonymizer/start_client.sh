#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# The client reaches the gateway on the shared network, which the backend stack creates
if ! docker network inspect loveland-shared >/dev/null 2>&1; then
  echo "Error: Docker network 'loveland-shared' not found."
  echo "Run ../start_anonymizer.sh first so the backend stack creates it."
  exit 1
fi

echo "Building and starting the React test client..."
docker compose -f docker-compose.client.yml up -d --build

echo "React test client is running at http://localhost:3020"

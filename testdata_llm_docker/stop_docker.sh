#!/usr/bin/env bash
# Stop and remove the test-data containers. The model files stay in ./models, so the next start does not download again.
set -euo pipefail
cd "$(cd "$(dirname "$0")" && pwd)"
echo "Stopping the test-data containers..."
if docker compose version >/dev/null 2>&1; then docker compose down
elif command -v docker-compose >/dev/null 2>&1; then docker-compose down
else echo "Error: Docker Compose is not installed or not in PATH." >&2; exit 1; fi
echo "Stopped (the model in ./models is kept; delete that folder to free the disk)."

#!/usr/bin/env bash
# Stop and remove the test-data containers. The model files stay in /srv/models/ollama (shared with the other stacks), so the next start does not download again.
set -euo pipefail
cd "$(cd "$(dirname "$0")" && pwd)"
echo "Stopping the test-data containers..."
if docker compose version >/dev/null 2>&1; then docker compose down
elif command -v docker-compose >/dev/null 2>&1; then docker-compose down
else echo "Error: Docker Compose is not installed or not in PATH." >&2; exit 1; fi
echo "Stopped (the model in /srv/models/ollama is kept; free the disk with: docker run --rm -v /srv/models/ollama:/root/.ollama/models ollama/ollama rm <model>)."

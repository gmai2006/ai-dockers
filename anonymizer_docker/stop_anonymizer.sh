#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Stopping the anonymizer..."
docker compose -f docker-compose.yml down

echo "Anonymizer stopped."

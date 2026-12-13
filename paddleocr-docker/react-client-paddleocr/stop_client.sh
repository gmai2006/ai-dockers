#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Stopping PaddleOCR React test client..."
docker compose -f docker-compose.client.yml down

echo "PaddleOCR React test client stopped."

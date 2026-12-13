#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Stopping Spark Dashboard container..."
docker compose down

echo "Spark Dashboard stopped. Dashboard layout state is preserved in volume 'spark-dashboard-state'."

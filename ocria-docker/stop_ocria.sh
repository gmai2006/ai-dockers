#!/usr/bin/env bash
set -euo pipefail

# Navigate to the directory where this script lives
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Stopping OCRia-nano-1 container..."
docker compose down

echo "Container stopped. Model cache in ./hf_cache has been preserved."

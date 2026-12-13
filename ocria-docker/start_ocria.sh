#!/usr/bin/env bash
set -euo pipefail

# Navigate to the directory where this script lives
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Ensure local cache directory exists so Docker doesn't create it as root
mkdir -p ./hf_cache

echo "Building and deploying OCRia-nano-1 container..."
docker compose up -d --build

echo ""
echo "Container deployed successfully."
echo "API Endpoint: http://localhost:11000/ocr"
echo "Health Check: http://localhost:11000/health"
echo "View logs:    docker compose logs -f"

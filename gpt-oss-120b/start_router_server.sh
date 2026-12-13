#!/usr/bin/env bash
set -euo pipefail

# Ensure AC power performance profile is active on RTX Spark laptop
if command -v powerprofilesctl >/dev/null 2>&1; then
  powerprofilesctl set performance || true
fi

# Start llama-server in Router Mode
# Change --models-max 1 to --models-max 2 to keep both models loaded simultaneously in 128 GB RAM
llama-server \
  --models-preset "$HOME/models/presets.ini" \
  --models-max 1 \
  --host 127.0.0.1 \
  --port 12000 \
  --jinja \
  -b 2048 \
  -ub 512 \
  -t 10

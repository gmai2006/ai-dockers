#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export HOST_PORT="${HOST_PORT:-4000}"
export INTERNAL_PORT="${INTERNAL_PORT:-3000}"

# Automatically detect the host docker group GID for /var/run/docker.sock access
if getent group docker >/dev/null 2>&1; then
  export DOCKER_GID="$(getent group docker | cut -d: -f3)"
else
  export DOCKER_GID="0"
fi

echo "Detected Docker GID: ${DOCKER_GID}"
echo "Mapping Host Port ${HOST_PORT} -> Container Port ${INTERNAL_PORT}"

if [[ "${1:-}" == "--build" ]]; then
  echo "Building Spark Dashboard locally for $(uname -m) and starting container..."
  docker compose up -d --build
else
  echo "Starting Spark Dashboard container on $(uname -m)..."
  docker compose up -d
fi

sleep 3

if ! docker ps --filter "name=spark-dashboard" --filter "status=running" | grep -q spark-dashboard; then
  echo ""
  echo "ERROR: spark-dashboard container exited unexpectedly. Recent logs:"
  docker logs --tail 40 spark-dashboard || true
  exit 1
fi

echo ""
echo "Spark Dashboard container is running."
echo "Checking HTTP endpoint at http://localhost:${HOST_PORT} ..."
if command -v curl >/dev/null 2>&1; then
  if curl -fsS -o /dev/null --max-time 5 "http://127.0.0.1:${HOST_PORT}"; then
    echo "SUCCESS: Spark Dashboard is reachable at http://localhost:${HOST_PORT}"
  else
    echo "WARNING: Container is running, but http://localhost:${HOST_PORT} did not respond yet."
    echo "Recent container logs:"
    docker logs --tail 25 spark-dashboard || true
  fi
else
  echo "Access the UI at: http://localhost:${HOST_PORT}"
fi

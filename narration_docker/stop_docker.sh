#!/usr/bin/env bash
# Stop and remove the narration containers (narration-ollama, narration-api); frees about 15 GB of memory.
# The model files stay in /srv/models/ollama (a bind mount), so the next ./start_docker.sh does not download them again.
#
#   ./stop_docker.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
command -v docker >/dev/null || { echo "docker is not installed or not on the PATH" >&2; exit 1; }
docker compose -f "$HERE/docker-compose-narration.yml" down "$@"
echo "==> stopped; the model is kept in ${MODELS_DIR:-/srv/models}/ollama"

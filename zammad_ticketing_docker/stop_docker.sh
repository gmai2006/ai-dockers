#!/usr/bin/env bash
# Stops the local Zammad help desk.
#   ./stop_docker.sh           stop and remove the containers; the data volumes are kept
#   ./stop_docker.sh --purge   also remove the volumes (database, search index, files) and
#                              secrets.env: the next start begins from an empty Zammad
set -euo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

if [ "${1:-}" = "--purge" ]; then
  compose --profile test down --volumes --remove-orphans
  rm -f "$ZD_DIR/secrets.env"
  echo "Stopped; volumes and secrets.env removed"
else
  compose --profile test down --remove-orphans
  echo "Stopped; data kept (use --purge to remove it)"
fi

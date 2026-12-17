#!/usr/bin/env bash
# Builds and starts the anonymizer (anonymizer-api). Needs the two EgoBlur ONNX models in
# /srv/models/egoblur (see README.md, "Models"); without them the service cannot start.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
url=${ANONYMIZER_URL:-http://localhost:10020}
MODELS_DIR=${MODELS_DIR:-/srv/models}
export MODELS_DIR
egoblur="$MODELS_DIR/egoblur"
mkdir -p "$egoblur"

missing=()
for m in ego_blur_face.onnx ego_blur_lp.onnx; do
  [[ -f "$egoblur/$m" ]] || missing+=("$m")
done
if (( ${#missing[@]} == 2 )); then
  echo "Error: no model in $egoblur (${missing[*]})." >&2
  echo "Export them once from Meta's EgoBlur .jit files (README.md, \"Models\")." >&2
  exit 1
elif (( ${#missing[@]} == 1 )); then
  echo "Warning: ${missing[0]} is missing; only the other detector will run." >&2
fi

echo "Building and starting the anonymizer..."
docker compose -f docker-compose.yml up -d --build

deadline=$((SECONDS + 120))
until curl -fsS -m 5 "$url/health" >/dev/null 2>&1; do
  if (( SECONDS >= deadline )); then
    echo "No answer at $url/health after 120s. Last lines:" >&2
    docker logs --tail 10 anonymizer-api >&2 || true
    exit 1
  fi
  sleep 3
done
curl -fsS "$url/health"; echo
echo "Anonymizer is up."
echo " - API: $url   (other containers: http://anonymizer-api:8000)"
echo " - Swagger Docs: $url/docs"

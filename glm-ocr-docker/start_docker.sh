#!/usr/bin/env bash
set -euo pipefail

# Navigate to the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
# The shared model folder /srv/models (as ../gpt-oss-120b, ../ai-cpu-stack). Created here so it belongs to you,
# not to root (Docker would create it as root). Set MODELS_DIR for another folder.
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/ollama"
export MODELS_DIR

# GPU is used automatically when Docker can see an NVIDIA GPU (NVIDIA Container Toolkit / CDI).
#   ./start_docker.sh         auto-detect
#   ./start_docker.sh --gpu   require the GPU
#   ./start_docker.sh --cpu   force CPU
FILES=(-f docker-compose.yml)
MODE="${1:-auto}"
HAS_GPU=false
if docker info 2>/dev/null | grep -qiE 'nvidia\.com/gpu|Runtimes:.*nvidia'; then
    HAS_GPU=true
fi
case "$MODE" in
    --gpu)
        if [[ "$HAS_GPU" != true ]]; then
            echo "Error: --gpu needs the NVIDIA Container Toolkit (no NVIDIA device in 'docker info')." >&2
            exit 1
        fi
        FILES+=(-f docker-compose.gpu.yml) ;;
    --cpu) ;;
    auto) [[ "$HAS_GPU" == true ]] && FILES+=(-f docker-compose.gpu.yml) ;;
    *) echo "Usage: $0 [--gpu|--cpu]" >&2; exit 1 ;;
esac
if [[ " ${FILES[*]} " == *gpu* ]]; then
    echo "Mode: GPU (Ollama runs GLM-OCR on the NVIDIA GPU)."
else
    echo "Mode: CPU (slow: about 1-4 min per page; see README)."
fi

# Support both Docker Compose V2 ('docker compose') and V1 ('docker-compose')
if docker compose version >/dev/null 2>&1; then
    COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE=(docker-compose)
else
    echo "Error: Docker Compose is not installed or not in PATH." >&2
    exit 1
fi

echo "Building and starting GLM-OCR stack (ollama + gateway + react-client)..."
"${COMPOSE[@]}" "${FILES[@]}" up -d --build

GW="${GATEWAY_PORT:-11002}"
echo ""
echo "GLM-OCR is starting. The first start downloads the model (~2.7 GB): docker logs -f glmocr-ollama"
echo " - Test client:  http://localhost:${CLIENT_PORT:-3002}"
echo " - Gateway API:  http://localhost:${GW}"
echo " - Swagger docs: http://localhost:${GW}/docs"
echo " - Health:       http://localhost:${GW}/health"

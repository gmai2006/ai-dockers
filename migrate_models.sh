#!/usr/bin/env bash
# Copies the models the AI stacks downloaded before 2026-12-15 (Docker volumes and ./models folders) into the
# shared host model folder /srv/models (as ../gpt-oss-120b), so nothing is downloaded again:
#   Ollama stores  -> /srv/models/ollama          (one store; blobs are content-addressed, so the stores merge)
#   PaddleOCR      -> /srv/models/paddleocr
#   Hugging Face   -> /srv/models/huggingface/hub
# It only copies (cp -n: a file already there is kept); the old volumes and folders are left for you to delete.
# Unfinished downloads (*-partial*) are skipped. Safe to run again.
#   ./migrate_models.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODELS_DIR=${MODELS_DIR:-/srv/models}
mkdir -p "$MODELS_DIR/ollama" "$MODELS_DIR/paddleocr" "$MODELS_DIR/huggingface/hub"

# copy <docker -v source> <path inside it> <target folder>
copy() {
  echo "==> $1:$2 -> $3"
  docker run --rm -v "$1:/src:ro" -v "$3:/dst" alpine sh -c \
    "[ -d '/src$2' ] || { echo '   (nothing there)'; exit 0; }
     cd '/src$2' && find . -type d -exec mkdir -p '/dst/{}' \; &&
     find . -type f ! -name '*-partial*' -exec sh -c 'for f; do [ -e \"/dst/\$f\" ] || cp -p \"\$f\" \"/dst/\$f\"; done' sh {} +"
}

vol() { docker volume inspect "$1" >/dev/null 2>&1; }

for v in ai-cpu-stack_ollama_data chat_agent_ollama_data glm-ocr-docker_glmocr_ollama vision_docker_vision_ollama_data; do
  vol "$v" && copy "$v" /models "$MODELS_DIR/ollama"
done
for d in "$HERE/narration_docker/models" "$HERE/testdata_llm_docker/models"; do
  [[ -d "$d/models" ]] && copy "$d" /models "$MODELS_DIR/ollama"
done
vol paddleocr-docker_paddleocr_models && copy paddleocr-docker_paddleocr_models "" "$MODELS_DIR/paddleocr"
for v in ai-cpu-stack_hf_cache chat_agent_hf_cache; do
  vol "$v" && copy "$v" "" "$MODELS_DIR/huggingface/hub"
done
[[ -d "$HERE/ocria-docker/hf_cache" ]] && copy "$HERE/ocria-docker/hf_cache" "" "$MODELS_DIR/huggingface"

echo "==> models in $MODELS_DIR/ollama:"
docker run --rm -e OLLAMA_NOPRUNE=1 -v "$MODELS_DIR/ollama:/root/.ollama/models" --entrypoint sh ollama/ollama \
  -c 'ollama serve >/dev/null 2>&1 & sleep 3; ollama list'
du -sh "$MODELS_DIR"/*/ 2>/dev/null
echo "Done. When the stacks run from $MODELS_DIR, remove the old copies, e.g.:"
echo "  docker volume rm ai-cpu-stack_ollama_data chat_agent_ollama_data glm-ocr-docker_glmocr_ollama paddleocr-docker_paddleocr_models ai-cpu-stack_hf_cache chat_agent_hf_cache"
echo "  sudo rm -rf $HERE/narration_docker/models $HERE/testdata_llm_docker/models   (owned by root)"

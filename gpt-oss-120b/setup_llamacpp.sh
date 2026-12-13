#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Installing build and Python venv dependencies ==="
sudo apt update && sudo apt install -y build-essential cmake git libcurl4-openssl-dev python3-pip python3-venv python3-full jq

echo "=== 2. Configuring CUDA 13.4 environment ==="
CUDA_DIR="/usr/local/cuda-13.4"
if [ ! -x "$CUDA_DIR/bin/nvcc" ] && [ -x "/usr/local/cuda/bin/nvcc" ]; then
  CUDA_DIR="/usr/local/cuda"
fi

if [ ! -x "$CUDA_DIR/bin/nvcc" ]; then
  echo "Error: nvcc not found in /usr/local/cuda-13.4/bin or /usr/local/cuda/bin." >&2
  exit 1
fi

export PATH="$CUDA_DIR/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_DIR/lib64:${LD_LIBRARY_PATH:-}"

if ! grep -q "$CUDA_DIR/bin" "$HOME/.bashrc"; then
  echo "export PATH=\"$CUDA_DIR/bin:\$PATH\"" >> "$HOME/.bashrc"
fi
if ! grep -q "$CUDA_DIR/lib64" "$HOME/.bashrc"; then
  echo "export LD_LIBRARY_PATH=\"$CUDA_DIR/lib64:\$LD_LIBRARY_PATH\"" >> "$HOME/.bashrc"
fi

echo "Using nvcc: $(which nvcc)"
nvcc --version

echo "=== 3. Cloning and building llama.cpp for Blackwell (SM 12.1) ==="
if [ ! -d "$HOME/llama.cpp" ]; then
  git clone https://github.com/ggml-org/llama.cpp.git "$HOME/llama.cpp"
fi
cd "$HOME/llama.cpp"

# Remove any stale build cache before configuring
rm -rf build

cmake -B build \
  -DGGML_CUDA=ON \
  -DCMAKE_CUDA_COMPILER="$CUDA_DIR/bin/nvcc" \
  -DCMAKE_CUDA_ARCHITECTURES="121a-real" \
  -DGGML_CUDA_FA_ALL_QUANTS=ON \
  -DLLAMA_CURL=ON

cmake --build build --config Release -j "$(nproc)"

if ! grep -q 'llama.cpp/build/bin' "$HOME/.bashrc"; then
  echo 'export PATH="$HOME/llama.cpp/build/bin:$PATH"' >> "$HOME/.bashrc"
fi

echo "=== 4. Installing Hugging Face CLI in isolated venv & downloading models ==="
HF_VENV="$HOME/hf-venv"
if [ ! -d "$HF_VENV" ]; then
  python3 -m venv "$HF_VENV"
fi

"$HF_VENV/bin/pip" install --upgrade pip
"$HF_VENV/bin/pip" install -U "huggingface_hub[cli]" hf_transfer

# Use 'hf' CLI if available in newer huggingface_hub, otherwise fallback to 'huggingface-cli'
if [ -x "$HF_VENV/bin/hf" ]; then
  HF_CMD="$HF_VENV/bin/hf"
else
  HF_CMD="$HF_VENV/bin/huggingface-cli"
fi

mkdir -p "$HOME/models/gpt-oss-120b" "$HOME/models/qwen3-coder-next"

HF_HUB_ENABLE_HF_TRANSFER=1 "$HF_CMD" download \
  ggml-org/gpt-oss-120b-GGUF \
  --include "gpt-oss-120b-MXFP4.gguf" \
  --local-dir "$HOME/models/gpt-oss-120b"

HF_HUB_ENABLE_HF_TRANSFER=1 "$HF_CMD" download \
  Qwen/Qwen3-Coder-Next-GGUF \
  --include "*Q4_K_M*" \
  --local-dir "$HOME/models/qwen3-coder-next"

echo "=== 5. Copying presets.ini with resolved HOME path ==="
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sed "s|/home/\$USER|$HOME|g" "$SCRIPT_DIR/presets.ini" > "$HOME/models/presets.ini"

echo "=== 6. Adding CLI switching aliases to ~/.bashrc ==="
if ! grep -q 'switch-model()' "$HOME/.bashrc"; then
  cat << 'EOF' >> "$HOME/.bashrc"

# llama.cpp Router Mode CLI Helpers
switch-model() {
  curl -s -X POST http://127.0.0.1:12000/models/load \
    -H "Content-Type: application/json" \
    -d "{\"model\": \"$1\"}" | jq .
}

alias code-architect='llama-cli --server-base http://127.0.0.1:12000'
alias code-fast='llama-cli --server-base http://127.0.0.1:12000'
EOF
fi

echo "Setup complete! Run 'source ~/.bashrc' to activate new PATH and aliases."

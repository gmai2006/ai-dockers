cat << 'EOF' > ~/rtx-spark-setup/start_qwen_cli.sh
#!/usr/bin/env bash
set -euo pipefail

# Ensure AC power performance profile is active on RTX Spark laptop
if command -v powerprofilesctl >/dev/null 2>&1; then
  powerprofilesctl set performance || true
fi

# Locate llama-cli binary
LLAMA_CLI="${LLAMA_CLI:-$HOME/llama.cpp/build/bin/llama-cli}"
if ! command -v "$LLAMA_CLI" >/dev/null 2>&1 && [ ! -x "$LLAMA_CLI" ]; then
  LLAMA_CLI="$(command -v llama-cli || true)"
fi

if [ -z "$LLAMA_CLI" ] || [ ! -x "$LLAMA_CLI" ]; then
  echo "Error: llama-cli binary not found in ~/llama.cpp/build/bin or PATH." >&2
  exit 1
fi

# Locate Qwen3-Coder-Next GGUF model (first shard if multi-part)
MODEL_DIR="$HOME/models/qwen3-coder-next"
MODEL_PATH=$(ls "$MODEL_DIR"/*.gguf 2>/dev/null | sort | head -n 1 || true)

if [ -z "$MODEL_PATH" ] || [ ! -f "$MODEL_PATH" ]; then
  echo "Error: No .gguf model file found in $MODEL_DIR." >&2
  echo "Download Qwen3-Coder-Next first before running this script." >&2
  exit 1
fi

echo "Starting standalone llama-cli with model: $MODEL_PATH"
echo "Controls: Enter = send | \\ + Enter = multi-line | Ctrl+C = interrupt | /exit = quit"
echo "--------------------------------------------------------------------------------"

exec "$LLAMA_CLI" \
  -m "$MODEL_PATH" \
  -ngl 99 \
  -c 131072 \
  -fa on \
  -ctk q8_0 \
  -ctv q8_0 \
  --temp 0.6 \
  --top-p 0.95 \
  -b 2048 \
  -ub 512 \
  -t 10 \
  --jinja \
  "$@"
EOF

chmod +x ~/rtx-spark-setup/start_qwen_cli.sh

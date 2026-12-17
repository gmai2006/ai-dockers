# NVIDIA RTX Spark (N1X) Local Coding Setup — Ubuntu ARM64

Complete configuration and helper scripts to compile `llama.cpp` for Blackwell (`SM 12.1`) with CUDA 13.4, download **`gpt-oss-120b`** and **`Qwen3-Coder-Next`**, and run `llama-server` in Router Mode on an **NVIDIA RTX Spark (128 GB Unified LPDDR5X)** laptop running **Ubuntu ARM64**.

## Included Files

- **`setup_llamacpp.sh`**: Automated setup script that configures CUDA 13.4 paths (`/usr/local/cuda-13.4`), compiles `llama.cpp` with native CUDA `121a-real` kernels, creates an isolated Python virtual environment (`~/hf-venv`) to install the Hugging Face CLI (`hf`) under Ubuntu PEP 668 rules, downloads model weights into `/srv/models/`, installs `presets.ini` (with `$USER` resolved to your home path), and adds helper functions to `~/.bashrc`.
- **`presets.ini`**: `llama-server` Router Mode presets for `gpt-oss-120b` (MXFP4) and `Qwen3-Coder-Next` (Q4_K_M) with 128K context (`131072`) and `q8_0` KV cache quantization.
- **`start_router_server.sh`**: Enables Ubuntu's `performance` power profile and starts `llama-server` in Router Mode on **`127.0.0.1:12000`** (`-b 2048`, `-ub 512`, `-t 10`, `--jinja`).
- **`README.md`**: Setup and usage instructions.

## Model Files (under `/srv/models/`)

| Model ID | File | Approx. size |
|---|---|---|
| `gpt-oss-120b` | `gpt-oss-120b/gpt-oss-120b-MXFP4.gguf` (single file) | ~63 GB |
| `qwen3-coder-next` | `qwen3-coder-next/Qwen3-Coder-Next-Q4_K_M/Qwen3-Coder-Next-Q4_K_M-00001-of-00004.gguf` (4 shards; llama.cpp loads the rest automatically) | ~46 GB |

> The Hugging Face file name is case-sensitive: use `--include "gpt-oss-120b-MXFP4.gguf"`. A lowercase `*mxfp4*` pattern matches nothing and leaves the model folder empty.

To (re)download a model manually:
```bash
~/hf-venv/bin/hf download ggml-org/gpt-oss-120b-GGUF \
  --include "gpt-oss-120b-MXFP4.gguf" --local-dir /srv/models/gpt-oss-120b
```

---

## Quick Start

### 1. Make Scripts Executable and Run Setup
```bash
chmod +x setup_llamacpp.sh start_router_server.sh
./setup_llamacpp.sh
source ~/.bashrc
```

Verify that your Blackwell GPU is detected:
```bash
llama-cli --list-devices
```

### 2. Start `llama-server` in Router Mode
```bash
./start_router_server.sh
```
The server listens on `http://127.0.0.1:12000` (port 8080 is intentionally avoided because other apps use it). Models are loaded on demand, so the first request to a model is slow while the weights load.

> **Dual-Model Tip:** With 128 GB of unified memory you can keep both `gpt-oss-120b` (~63 GB) and `Qwen3-Coder-Next` (~46 GB) loaded at once. Edit `start_router_server.sh` and change `--models-max 1` to `--models-max 2`.

Check that the server is up and see which models it knows:
```bash
curl -s http://127.0.0.1:12000/v1/models
```

---

## Talking to the Model from the CLI

Start the server first (step 2), then use any of the following from another terminal.

### Interactive chat with `llama-cli`
```bash
llama-cli --server-base http://127.0.0.1:12000
```
`llama-cli` connects to the running server and prints a menu:
```
Available models:
  1. gpt-oss-120b
  2. qwen3-coder-next
Select model by number:
```
Type `1` (architecture / reasoning) or `2` (fast coding), then chat at the `>` prompt. Press `Ctrl+C` to quit.

> Do **not** use `--model-url` or `-m` for this. `--model-url` downloads a model, and `-m` does not select a model when attached to a server.

### One-shot prompt (non-interactive)
```bash
echo 1 | llama-cli --server-base http://127.0.0.1:12000 -st -p "Explain this regex: ^\d{3}-\d{4}$"
```
`-st` (single turn) exits after one answer; `echo 1` answers the model menu (use `2` for Qwen).

### Plain `curl` (OpenAI-compatible API)
```bash
curl -s http://127.0.0.1:12000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"gpt-oss-120b","messages":[{"role":"user","content":"Write a bash one-liner to count lines in *.py"}]}' \
  | jq -r '.choices[0].message.content'
```
Use `"model":"qwen3-coder-next"` for the coding model.

### Pre-load a model (avoid first-request delay)
```bash
curl -s -X POST http://127.0.0.1:12000/models/load \
  -H 'Content-Type: application/json' -d '{"model":"gpt-oss-120b"}'
```
`setup_llamacpp.sh` also installs a `switch-model <name>` shell function that does the same:
```bash
switch-model gpt-oss-120b
switch-model qwen3-coder-next
```
With `--models-max 1`, loading one model unloads the other.

### CLI coding agents (OpenCode, Cline, Aider)
Configure the agent's OpenAI-compatible provider with:
- **Base URL:** `http://127.0.0.1:12000/v1`
- **API Key:** `not-needed`
- **Model IDs:** `gpt-oss-120b` or `qwen3-coder-next`

---

## Troubleshooting

- **"model not found" / server fails to load a model:** confirm the file exists (`ls -lh /srv/models/gpt-oss-120b/`) and that `/srv/models/presets.ini` contains real paths (e.g. `/home/<you>/models/...`), not a literal `$USER`. Regenerate it with `sed "s|/home/\$USER|$HOME|g" presets.ini > /srv/models/presets.ini`.
- **`error: invalid argument: --server-base`:** you are running an older `llama-cli` from `/usr/bin` (apt package) instead of the one built by `setup_llamacpp.sh`. Run `source ~/.bashrc` (or open a new terminal) and check `type -a llama-cli` lists `~/llama.cpp/build/bin/llama-cli` first, or call it by full path.
- **Port already in use:** change `--port` in `start_router_server.sh` and use the same port in the commands above.
- **`code-architect` / `code-fast` aliases don't work:** the aliases installed by older versions of `setup_llamacpp.sh` use `--model-url`, which is wrong. Replace them with `alias code-architect='llama-cli --server-base http://127.0.0.1:12000'` (same for `code-fast`) and pick the model from the menu.

---

## Performance & Long-Context Notes

- **AC Power & TDP:** Always plug in your charger and ensure `powerprofilesctl set performance` is active so the N1X sustains its full laptop TDP and LPDDR5X memory bandwidth.
- **KV Cache Quantization (`flash-attn = on`, `cache-type-k/v = q8_0`):** Configured in `presets.ini` to halve memory usage at 128K context without degrading code accuracy.
- **Full GPU offload:** `n-gpu-layers = 99` in `presets.ini` places all layers on the GPU's unified memory.
- **Flush Page Cache (if swapping large models):**
  ```bash
  sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
  ```

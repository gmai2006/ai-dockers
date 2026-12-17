# qwen3_coder_docker

This folder runs **Qwen3-Coder-Next** (Apache-2.0, Q4_K_M GGUF) locally in Docker. It is served by
[llama.cpp](https://github.com/ggml-org/llama.cpp)'s `llama-server`, which has an **OpenAI-compatible HTTP API**.

It replaces Qwen3-Coder-30B-A3B-Instruct, the model recommended in `ds9backend/solutions/ai_models_for_parsing.md` for the stored-procedure gaps
of the MySQL → PostgreSQL converter. Those gaps are continue handlers, result-set procedures, `@user`
variables, unmapped functions, dynamic SQL and partitioning.

The model is a mixture-of-experts. It has 80B parameters, but only about 3B are active per token. That is
why it runs at usable speed on a CPU with enough RAM. The weights are **not downloaded**: they are read from
`/srv/models/qwen3-coder-next/Qwen3-Coder-Next-Q4_K_M/` (4 split files, ~48 GB), which is mounted read-only at `/models`.

| File | Purpose |
|------|---------|
| `Dockerfile` | Uses the pinned `ghcr.io/ggml-org/llama.cpp:server-b12855` image and sets the defaults (model path, context, KV cache, chat template, health check) |
| `docker-compose.yml` | CPU service `qwen3-coder`: port `127.0.0.1:8095`, read-only model bind mount, memory limit, `loveland-shared` network |
| `docker-compose.gpu.yml` | Optional NVIDIA overlay that uses the CUDA image and offloads the layers to the GPU |
| `.env.example` | Every tunable setting; `start_docker.sh` copies it to `.env` on first use |
| `start_docker.sh` | Builds, starts and waits until the model is loaded. Options: `--gpu`, `--no-wait` |
| `stop_docker.sh` | Stops the server (the model files are never touched) |
| `examples/client.py` | Client using only the Python standard library (no dependencies) |

## Do we need a FastAPI wrapper?

**No.** `llama-server` already provides an HTTP API:

| Endpoint | Use |
|----------|-----|
| `POST /v1/chat/completions` | OpenAI Chat Completions (streaming, `response_format` JSON schema, tools) |
| `POST /v1/completions` | Plain text completion |
| `GET /v1/models` | Lists the served model (alias `qwen3-coder-next`) |
| `GET /health` | `{"status":"ok"}` once the model is loaded (503 while loading) |
| `GET /metrics` | Prometheus metrics |
| `GET /` | Built-in chat web UI, for trying prompts by hand |

Any OpenAI client can call it: the `openai` Python package, `httpx`, `curl`, Java's `HttpClient`, or LangChain.
A FastAPI layer would only be worth adding for **domain logic**. That means prompt templates, validating the
answer with pglast or PostgreSQL, caching, and retries. That logic belongs in `ds9backend` itself, next to the
converter (see *Calling it from ds9backend* below), not in a second service.

## Requirements

| | CPU (default) | GPU overlay |
|---|---|---|
| RAM | about 48 GB for the Q4_K_M weights plus the KV cache (small: only 12 of the 48 layers use full attention). Keep at least 56 GB free | same |
| Disk | the GGUF files in `/srv/models/qwen3-coder-next/Qwen3-Coder-Next-Q4_K_M/` (~48 GB) | same |
| Other | Docker with Compose v2 | NVIDIA driver plus the **NVIDIA Container Toolkit** (`docker info` must list an `nvidia` runtime) |

This machine is aarch64 (10 Cortex-X925 + 10 Cortex-A725 cores, 120 GB unified memory, RTX Spark GPU). Docker has
no `nvidia` runtime installed, so use the **CPU mode**. The GPU overlay needs the toolkit.

## How to run

```bash
cd ~/apps/qwen3_coder_docker
./start_docker.sh             # checks the model files exist, starts, then waits for /health (~1–2 min)
./stop_docker.sh              # stops and removes the container
./start_docker.sh --gpu       # NVIDIA overlay (needs the container toolkit)
docker logs -f qwen3-coder    # load progress
```

Try it:

```bash
curl -s http://localhost:8095/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{
  "model": "qwen3-coder-next", "temperature": 0,
  "messages": [{"role": "user", "content": "Convert to PostgreSQL: SELECT IFNULL(a, 0) FROM t LIMIT 5, 10"}]
}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["choices"][0]["message"]["content"])'

python3 examples/client.py                          # converts a small MySQL procedure
```

You can also open <http://localhost:8095/> for the chat UI.

## Configuration (`.env`)

| Variable | Default | Notes |
|----------|---------|-------|
| `QWEN_BIND` / `QWEN_PORT` | `127.0.0.1` / `8095` | Ports 8080 and 8090 are already used on this host. The API has no authentication, so keep it on `127.0.0.1` |
| `MODEL_DIR` / `MODEL_FILE` | `/srv/models/qwen3-coder-next/Qwen3-Coder-Next-Q4_K_M` / `…-00001-of-00004.gguf` | Host directory mounted at `/models`, and the first file of the split model |
| `MODEL_ALIAS` | `qwen3-coder-next` | The `model` value that clients send |
| `CTX_SIZE` | `131072` | The model supports 256k. The KV cache is `q8_0` |
| `THREADS` | `10` | The 10 fast X925 cores. All 20 threads (adding the A725 cores) measured ~2.7x slower |
| `PARALLEL` | `1` | Concurrent requests (slots); the context is split between them |
| `MEM_LIMIT` | `64g` | Container memory cap (the mapped weights use ~50 GB) |
| `TEMP` / `TOP_P` | `0.6` / `0.95` | Default sampling; a request's own `temperature`/`top_p` wins |
| `N_CPU_MOE` | `0` | GPU overlay only: number of layers whose experts stay on the CPU (raise it on a small card) |
| `LLAMA_IMAGE_TAG(_CUDA)` | `server-b12855` / `server-cuda-b12855` | The pinned llama.cpp build. To upgrade, change the tag and run `./start_docker.sh` |

Any other `llama-server` option can be set as an environment variable in `docker-compose.yml`. Run
`docker run --rm ghcr.io/ggml-org/llama.cpp:server-b12855 --help` to see the variable for each option.
For example, `LLAMA_ARG_CACHE_TYPE_K=f16` uses a full-precision KV cache.

## Calling it from code

### Where the API is reachable

| Caller | Base URL |
|--------|----------|
| Host (tests, CLI, IDE) | `http://localhost:8095/v1` |
| A container on the `loveland-shared` network | `http://qwen3-coder:8080/v1` |
| Another container (another compose network) | add `loveland-shared` to that service, or use `http://host.docker.internal:8095/v1` with `extra_hosts: ["host.docker.internal:host-gateway"]` |

### Python with the `openai` package

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8095/v1", api_key="unused")  # the local server needs no key
resp = client.chat.completions.create(
    model="qwen3-coder-next",
    temperature=0,
    messages=[
        {"role": "system", "content": "Convert MySQL 8 routines to PostgreSQL 18 PL/pgSQL. Reply with SQL only."},
        {"role": "user", "content": mysql_procedure},
    ],
)
print(resp.choices[0].message.content)
```

### Python with no dependencies

See `examples/client.py` (`chat()` and `extract_sql()`).

### Structured output (JSON schema)

Use this when the caller needs fields rather than free text:

```python
resp = client.chat.completions.create(
    model="qwen3-coder-next", temperature=0, messages=[...],
    response_format={"type": "json_schema", "json_schema": {"name": "conversion", "schema": {
        "type": "object",
        "properties": {"sql": {"type": "string"}, "notes": {"type": "array", "items": {"type": "string"}}},
        "required": ["sql"]}}},
)
```

### Calling it from ds9backend

This is implemented in `ds9backend/src/ds9sql/ai/` (see `ds9backend/code_generated_instructions/step_13.md`).
It is off by default. Enable it with `convert(..., ai=True)`, `?ai=true` on the HTTP API, `--ai` on the CLI, or
`DS9_AI_ENABLED=1`.

```bash
export DS9_AI_BASE_URL=http://localhost:8095/v1   # default; from a container: http://qwen3-coder:8080/v1
export DS9_AI_MODEL=qwen3-coder-next               # default
```

The converter sends only the routines that carry gap diagnostics:
* CONTINUE handlers;
* result-set procedures;
* `@user` variables;
* dynamic SQL;
* unknown or unmapped functions;
* invalid PL/pgSQL.

Each request includes the rule-based output and the converted DDL of the tables the routine uses. An answer is
accepted only after these checks pass:
* the PostgreSQL parser and the PL/pgSQL compiler (pglast);
* a shape check: the same routine name, and no destructive statements;
* an unknown-function check;
* optionally, `ai_verify`, which runs the answer on a scratch PostgreSQL.

Accepted output is labelled `-- AI_GENERATED`. Answers are cached in `~/.cache/ds9sql/ai`.

## What to expect

* **Start:** loading the ~48 GB of weights takes about 2 minutes from a cold page cache, under a minute when warm.
* **Speed (measured with 10 threads):** about 19 tokens/s for generation. A short procedure takes a few seconds and a
  large one under a minute. Read the real numbers from `docker logs qwen3-coder` (`eval time … tokens per second`).
* Use `temperature: 0` for repeatable output and cache the answers. The model's output is a **suggestion**, so
  always validate it before use.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `start_docker.sh`: "model not found" | Check `MODEL_DIR` / `MODEL_FILE` in `.env` |
| `start_docker.sh` keeps printing "still loading" | The weights are still loading. Watch `docker logs -f qwen3-coder` |
| The container is killed (exit 137) | Out of memory. Lower `CTX_SIZE`, raise `MEM_LIMIT`, or free RAM held by other stacks |
| `warning: no usable GPU found` in the logs | Expected with the CPU image |
| `--gpu`: "Docker has no 'nvidia' runtime" | Install `nvidia-container-toolkit`, run `sudo nvidia-ctk runtime configure --runtime=docker`, then restart Docker |

## What was verified

* `docker compose config` passes for both the CPU and the GPU overlay, and both scripts pass `bash -n`.
* With the real Qwen3-Coder-Next Q4_K_M files on this machine (llama.cpp b12855, CPU, aarch64):
  * `start_docker.sh` waited for `/health` and the container became `healthy` (about 2 minutes on a cold cache);
  * `/v1/models` listed `qwen3-coder-next`, and `examples/client.py` returned a correct PL/pgSQL procedure;
  * generation ran at ~19 tokens/s with 10 threads and ~7 tokens/s with 20; the container used ~50 GB.

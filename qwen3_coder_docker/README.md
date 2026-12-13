# qwen3_coder_docker

This folder runs **Qwen3-Coder-30B-A3B-Instruct** (Apache-2.0) locally in Docker. It is served by
[llama.cpp](https://github.com/ggml-org/llama.cpp)'s `llama-server`, which has an **OpenAI-compatible HTTP API**.

It is the model recommended in `ds9backend/solutions/ai_models_for_parsing.md` for the stored-procedure gaps
of the MySQL → PostgreSQL converter. Those gaps are continue handlers, result-set procedures, `@user`
variables, unmapped functions, dynamic SQL and partitioning.

The model is a mixture-of-experts. It has 30.5B parameters, but only about 3.3B are active per token. That is
why it runs at usable speed on a CPU with enough RAM, and this machine needs no GPU.

| File | Purpose |
|------|---------|
| `Dockerfile` | Uses the pinned `ghcr.io/ggml-org/llama.cpp:server-b12855` image and sets the defaults (model repo, context, chat template, health check) |
| `docker-compose.yml` | CPU service `qwen3-coder`: port `127.0.0.1:8095`, model volume, memory limit, `loveland-shared` network |
| `docker-compose.gpu.yml` | Optional NVIDIA overlay that uses the CUDA image and offloads the dense layers to the GPU |
| `.env.example` | Every tunable setting; `start_docker.sh` copies it to `.env` on first use |
| `start_docker.sh` | Builds, starts and waits until the model is loaded. Options: `--gpu`, `--no-wait` |
| `stop_docker.sh` | Stops the server. `--purge` also deletes the downloaded model |
| `examples/client.py` | Client using only the Python standard library (no dependencies) |

## Do we need a FastAPI wrapper?

**No.** `llama-server` already provides an HTTP API:

| Endpoint | Use |
|----------|-----|
| `POST /v1/chat/completions` | OpenAI Chat Completions (streaming, `response_format` JSON schema, tools) |
| `POST /v1/completions` | Plain text completion |
| `GET /v1/models` | Lists the served model (alias `qwen3-coder-30b`) |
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
| RAM | about 19 GB for the Q4_K_M weights plus about 3 GB of KV cache at 32k context. Keep at least 24 GB free | same; the experts stay in RAM |
| Disk | about 19 GB in the Docker volume `qwen3_coder_models` | same |
| Other | Docker with Compose v2 | NVIDIA driver plus the **NVIDIA Container Toolkit** (`docker info` must list an `nvidia` runtime) |

On this machine (i7-9750H, 6 cores; 62 GB RAM; GTX 1650 4 GB, with no `nvidia` Docker runtime installed), use the **CPU mode**.
The GPU overlay is for machines that have the toolkit installed.

## How to run

```bash
cd ~/apps/qwen3_coder_docker
./start_docker.sh             # the first start downloads ~18.6 GB from Hugging Face, then waits for /health
./stop_docker.sh              # stops; the downloaded model is kept
./stop_docker.sh --purge      # stops and deletes the model volume
./start_docker.sh --gpu       # NVIDIA overlay (needs the container toolkit)
docker logs -f qwen3-coder    # download / load progress
```

Try it:

```bash
curl -s http://localhost:8095/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "qwen3-coder-30b", "temperature": 0,
  "messages": [{"role": "user", "content": "Convert to PostgreSQL: SELECT IFNULL(a, 0) FROM t LIMIT 5, 10"}]
}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["choices"][0]["message"]["content"])'

python3 examples/client.py    # converts a small MySQL procedure
```

You can also open <http://localhost:8095/> for the chat UI.

## Configuration (`.env`)

| Variable | Default | Notes |
|----------|---------|-------|
| `QWEN_BIND` / `QWEN_PORT` | `127.0.0.1` / `8095` | Ports 8080 and 8090 are already used on this host. Bind to `0.0.0.0` only together with `LLAMA_API_KEY` |
| `MODEL_HF_REPO` | `unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF:Q4_K_M` | Other quants: `Q3_K_M` (~14.7 GB), `Q5_K_M` (~21.7 GB), `Q8_0` (~32.5 GB) |
| `MODEL_ALIAS` | `qwen3-coder-30b` | The `model` value that clients send |
| `CTX_SIZE` | `32768` | The model supports 256k. Each extra 32k of context costs about 3 GB of RAM |
| `THREADS` | `6` | Physical cores; hyper-threads do not help |
| `PARALLEL` | `1` | Concurrent requests (slots); the context is split between them |
| `MEM_LIMIT` | `28g` | Container memory cap |
| `N_CPU_MOE` | `48` | GPU overlay only: number of layers whose experts stay on the CPU (all 48 for a 4 GB card) |
| `LLAMA_API_KEY` | empty | When set, clients must send `Authorization: Bearer <key>` |
| `HF_TOKEN` | empty | Only needed for gated repos or to avoid download rate limits |
| `LLAMA_IMAGE_TAG(_CUDA)` | `server-b12855` / `server-cuda-b12855` | The pinned llama.cpp build. To upgrade, change the tag and run `./start_docker.sh` |

Any other `llama-server` option can be set as an environment variable in `docker-compose.yml`. Run
`docker run --rm ghcr.io/ggml-org/llama.cpp:server-b12855 --help` to see the variable for each option.
For example, `LLAMA_ARG_CACHE_TYPE_K=q8_0` halves the KV-cache memory.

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

client = OpenAI(base_url="http://localhost:8095/v1", api_key="unused")  # or LLAMA_API_KEY
resp = client.chat.completions.create(
    model="qwen3-coder-30b",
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
    model="qwen3-coder-30b", temperature=0, messages=[...],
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
export DS9_AI_MODEL=qwen3-coder-30b               # default
export DS9_AI_API_KEY=<LLAMA_API_KEY from .env>   # needed because .env sets LLAMA_API_KEY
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

* **First start:** the 18.6 GB download takes as long as your connection needs. Later starts load the model from the
  volume in roughly 10–60 s, depending on the page cache.
* **Speed on this CPU:** expect very roughly 8–15 tokens/s for generation and a few hundred tokens/s for prompt
  processing. A typical stored procedure therefore takes tens of seconds to a couple of minutes. This is an
  estimate; read the real numbers from `docker logs qwen3-coder` (`eval time … tokens per second`).
* Use `temperature: 0` for repeatable output and cache the answers. The model's output is a **suggestion**, so
  always validate it before use.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `start_docker.sh` keeps printing "still loading" | The download is still running. Watch `docker logs -f qwen3-coder` |
| The container is killed (exit 137) | Out of memory. Lower `CTX_SIZE`, use `Q3_K_M`, raise `MEM_LIMIT`, or free RAM held by other stacks |
| `warning: no usable GPU found` in the logs | Expected with the CPU image |
| `--gpu`: "Docker has no 'nvidia' runtime" | Install `nvidia-container-toolkit`, run `sudo nvidia-ctk runtime configure --runtime=docker`, then restart Docker |
| HTTP 401 | `LLAMA_API_KEY` is set; send `Authorization: Bearer <key>` |
| The download fails with 401/429 | Set `HF_TOKEN` in `.env` |

## What was verified

* The image builds, and `docker compose config` passes for both the CPU and the GPU overlay. Both scripts pass `bash -n`.
* The whole stack was tested end to end with a small stand-in model
  (`MODEL_HF_REPO=Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF:Q4_K_M`). The test covered:
  * `start_docker.sh` waited for `/health` and the container became `healthy`;
  * `/v1/models` listed `qwen3-coder-30b`, and `examples/client.py` got an answer;
  * the model was cached in the volume and reused after a stop and start;
  * another stack reached `http://qwen3-coder:8080/health` over `loveland-shared`;
  * `stop_docker.sh --purge` removed the container and the volume.
* The 18.6 GB Qwen3-Coder-30B-A3B weights themselves were **not** downloaded during setup. The first
  `./start_docker.sh` with the default `.env` does that.

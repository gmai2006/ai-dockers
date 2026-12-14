# Qwen3-Coder-Next (80B-A3B MoE, Q4_K_M GGUF) served by llama.cpp (llama-server).
#
# llama-server already exposes an OpenAI-compatible HTTP API (/v1/chat/completions, /v1/models, /health),
# so no extra web framework is needed. This image only pins the upstream build and sets defaults;
# every default can be overridden at run time (docker-compose.yml / .env).
#
# CPU build (default):  docker build -t qwen3-coder:cpu .
# CUDA build:           docker build --build-arg LLAMA_IMAGE_TAG=server-cuda-b12855 -t qwen3-coder:cuda .

ARG LLAMA_IMAGE_TAG=server-b12855
FROM ghcr.io/ggml-org/llama.cpp:${LLAMA_IMAGE_TAG}

# Model: local GGUF files, bind-mounted read-only at /models (see docker-compose.yml). Nothing is downloaded.
#   The model is split in 4 parts; llama.cpp loads the others when given the first one.
ENV LLAMA_ARG_MODEL=/models/Qwen3-Coder-Next-Q4_K_M-00001-of-00004.gguf \
    # Name the model is served under (the "model" field of API requests).
    LLAMA_ARG_ALIAS=qwen3-coder-next \
    LLAMA_ARG_CTX_SIZE=131072 \
    # Quantized KV cache halves its memory.
    LLAMA_ARG_CACHE_TYPE_K=q8_0 \
    LLAMA_ARG_CACHE_TYPE_V=q8_0 \
    # One request at a time gives the full context to that request.
    LLAMA_ARG_N_PARALLEL=1 \
    # Use the model's own chat template (needed for tool calling / structured output).
    LLAMA_ARG_JINJA=true \
    LLAMA_ARG_FLASH_ATTN=auto \
    LLAMA_ARG_ENDPOINT_METRICS=true \
    LLAMA_ARG_HOST=0.0.0.0 \
    LLAMA_ARG_PORT=8080

EXPOSE 8080

# Loading ~48 GB from disk can take a few minutes on a cold page cache.
HEALTHCHECK --interval=30s --timeout=10s --start-period=15m --retries=5 \
    CMD curl -fsS http://localhost:8080/health || exit 1

# Entrypoint (/app/llama-server) is inherited; configuration comes from the LLAMA_ARG_* environment variables.

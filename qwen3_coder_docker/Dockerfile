# Qwen3-Coder-30B-A3B-Instruct served by llama.cpp (llama-server).
#
# llama-server already exposes an OpenAI-compatible HTTP API (/v1/chat/completions, /v1/models, /health),
# so no extra web framework is needed. This image only pins the upstream build and sets defaults;
# every default can be overridden at run time (docker-compose.yml / .env).
#
# CPU build (default):  docker build -t qwen3-coder:cpu .
# CUDA build:           docker build --build-arg LLAMA_IMAGE_TAG=server-cuda-b12855 -t qwen3-coder:cuda .

ARG LLAMA_IMAGE_TAG=server-b12855
FROM ghcr.io/ggml-org/llama.cpp:${LLAMA_IMAGE_TAG}

# Model: GGUF from Hugging Face, downloaded on first start into the /models volume, then reused.
#   Q4_K_M ≈ 18.6 GB on disk / in RAM. Other quants: Q5_K_M (~21.7 GB), Q8_0 (~32.5 GB), Q3_K_M (~14.7 GB).
ENV LLAMA_ARG_HF_REPO=unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF:Q4_K_M \
    LLAMA_CACHE=/models \
    HF_HOME=/models/hf \
    # Name the model is served under (the "model" field of API requests).
    LLAMA_ARG_ALIAS=qwen3-coder-30b \
    # Context: 32k is enough for a stored procedure + its DDL + diagnostics; raise it if RAM allows.
    LLAMA_ARG_CTX_SIZE=32768 \
    # One request at a time gives the full context to that request.
    LLAMA_ARG_N_PARALLEL=1 \
    # Use the model's own chat template (needed for tool calling / structured output).
    LLAMA_ARG_JINJA=true \
    LLAMA_ARG_FLASH_ATTN=auto \
    LLAMA_ARG_ENDPOINT_METRICS=true \
    LLAMA_ARG_HOST=0.0.0.0 \
    LLAMA_ARG_PORT=8080

EXPOSE 8080
VOLUME ["/models"]

# The first start downloads ~18.6 GB, so allow a long start period before health failures count.
HEALTHCHECK --interval=30s --timeout=10s --start-period=60m --retries=5 \
    CMD curl -fsS http://localhost:8080/health || exit 1

# Entrypoint (/app/llama-server) is inherited; configuration comes from the LLAMA_ARG_* environment variables.

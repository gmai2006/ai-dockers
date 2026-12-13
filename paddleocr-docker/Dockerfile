# PaddleOCR + FastAPI image
# Default: CPU build (works on x86_64 and arm64/aarch64).
# GPU build (x86_64 + NVIDIA only): pass PADDLE_PACKAGE=paddlepaddle-gpu and
# PADDLE_INDEX=https://www.paddlepaddle.org.cn/packages/stable/cu126/
FROM python:3.11-slim

ARG PADDLE_PACKAGE=paddlepaddle
ARG PADDLE_VERSION=3.2.2
ARG PADDLE_INDEX=https://pypi.org/simple

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PADDLE_PDX_CACHE_HOME=/app/models \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 libglib2.0-0 libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "${PADDLE_PACKAGE}==${PADDLE_VERSION}" -i "${PADDLE_INDEX}" \
        --extra-index-url https://pypi.org/simple

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
RUN mkdir -p /app/models

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=3 \
    CMD curl -fs http://localhost:8000/health || exit 1

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GLANCES_OPT="-w"

# Install system dependencies required by psutil and Glances
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    linux-libc-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Glances with web UI and common extras
RUN pip install --no-cache-dir "glances[web,docker,gpu]"

EXPOSE 61208

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:61208/api/4/status || exit 1

CMD ["sh", "-c", "glances ${GLANCES_OPT}"]

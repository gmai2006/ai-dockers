# The API in front of the model (api.py). The model itself runs in the official ollama/ollama image (see docker-compose.yml).
FROM python:3.12-slim

LABEL description="Test-data generator: schema in, test_data.sql out, with a local LLM"

ENV PYTHONUNBUFFERED=1 \
    OLLAMA_URL=http://testdata-ollama:11434 \
    TESTDATA_MODEL=qwen3:30b-a3b-instruct-2507-q4_K_M

RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn[standard]>=0.30" "httpx>=0.27"

WORKDIR /app
COPY api.py .

EXPOSE 8000
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]

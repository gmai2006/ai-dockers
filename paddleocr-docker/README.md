# PaddleOCR FastAPI Docker

Runs [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) 3.x in a Docker container
behind a small **FastAPI** service. Upload an image, get back the recognized text,
a confidence score for each line, and each line's bounding box.

- Text detection and recognition use the official PP-OCR models (downloaded on first start).
- The models are cached in the shared host model folder `/srv/models/paddleocr`, so later starts are fast.
- CPU by default. Works on **x86_64 and arm64/aarch64** (e.g. DGX Spark, Apple Silicon hosts, Graviton).

## Included Files
- `Dockerfile`: builds a `python:3.11-slim` image with PaddlePaddle, PaddleOCR and FastAPI.
- `docker-compose.yml`: service `paddleocr`, port `11001:8000`, bind mount `/srv/models/paddleocr` (`MODELS_DIR`).
- `docker-compose.gpu.yml`: optional NVIDIA GPU override (x86_64 only, see below).
- `app.py`: the FastAPI application.
- `requirements.txt`: Python dependencies.
- `start_docker.sh`: builds the image and starts the container in detached mode.
- `stop_docker.sh`: stops and removes the container (the models in `/srv/models/paddleocr` are kept).
- `react-client-paddleocr/`: optional React test page at http://localhost:3001 (see its README).

## Usage
1. Unzip and enter the directory:
   ```bash
   unzip paddleocr_docker.zip
   cd paddleocr-docker
   chmod +x start_docker.sh stop_docker.sh
   ```
2. Build and start (the first build takes a few minutes; the first start downloads ~200 MB of models):
   ```bash
   ./start_docker.sh
   ```
3. Wait until it is healthy:
   ```bash
   curl http://localhost:11001/health
   # {"status":"ok","device":"cpu","loaded_langs":["en"]}
   ```
4. Stop it:
   ```bash
   ./stop_docker.sh
   ```

## API
Interactive docs (Swagger UI): `http://localhost:11001/docs`

| Method | Path      | Description |
|--------|-----------|-------------|
| GET    | `/health` | Status, device, and languages loaded |
| POST   | `/ocr`    | OCR an uploaded image (multipart form) |

`POST /ocr` form fields:

| Field       | Required | Default | Description |
|-------------|----------|---------|-------------|
| `file`      | yes      |         | Image file (PNG, JPG, BMP, TIFF, WEBP...) |
| `lang`      | no       | `en`    | PaddleOCR language code, e.g. `en`, `ch`, `japan`, `korean`, `fr`, `german`. A new language loads its model on first use. |
| `min_score` | no       | `0.0`   | Drop lines whose confidence is below this value |

Example:
```bash
curl -X POST http://localhost:11001/ocr -F "file=@invoice.png"
```
```json
{
  "filename": "invoice.png",
  "lang": "en",
  "text": "Hello PaddleOCR 2026\nInvoice #4521 Total: $99.50",
  "lines": [
    {"text": "Hello PaddleOCR 2026", "score": 0.9996, "box": [[19,23],[426,23],[426,57],[19,57]]},
    {"text": "Invoice #4521 Total: $99.50", "score": 0.9998, "box": [[...]]}
  ]
}
```

Python:
```python
import requests
with open("invoice.png", "rb") as f:
    r = requests.post("http://localhost:11001/ocr", files={"file": f}, data={"lang": "en"})
print(r.json()["text"])
```

PDFs are not accepted directly; convert pages to images first (e.g. `pdftoppm -png doc.pdf page`).

## Configuration
Set these as environment variables before `./start_docker.sh` (or in a `.env` file next to `docker-compose.yml`):

| Variable     | Default | Description |
|--------------|---------|-------------|
| `OCR_PORT`   | `11001` | Host port |
| `OCR_LANG`   | `en`    | Language loaded at startup |
| `OCR_DEVICE` | `cpu`   | `cpu` or `gpu:0` |

The maximum upload size is 20 MB (`MAX_UPLOAD_MB` in `docker-compose.yml`).

## GPU (optional, x86_64 only)
PaddlePaddle publishes GPU wheels only for x86_64. On an x86_64 host with an NVIDIA GPU and the
NVIDIA Container Toolkit:
```bash
./start_docker.sh --gpu
```
This installs `paddlepaddle-gpu` (CUDA 12.6 build) and sets `OCR_DEVICE=gpu:0`.
On arm64 hosts (including DGX Spark), use the default CPU mode.

Note: `stop_docker.sh` works for both modes.

## React test client (optional)
A browser page for trying the API: upload an image, see the detected boxes drawn on it, the text,
and each line's confidence. Start PaddleOCR first, then:
```bash
cd react-client-paddleocr
./start_client.sh     # http://localhost:3001
./stop_client.sh
```
Details in `react-client-paddleocr/README.md`.

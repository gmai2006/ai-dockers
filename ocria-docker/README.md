# OCRia-nano-1 FastAPI Docker

Runs the [llamaindex/OCRia-nano-1](https://huggingface.co/llamaindex/OCRia-nano-1) vision-language OCR model
in a Docker container behind a small **FastAPI** service. Upload an image and get back the text in it,
as Markdown by default.

Unlike classic OCR engines (such as PaddleOCR), OCRia is a generative model that follows a prompt. You can ask
for plain text, Markdown, a table, or only certain fields. It returns text only: no bounding boxes and no
confidence scores.

- The model is downloaded from Hugging Face on the first start and cached in the shared `/srv/models/huggingface` (`HF_HOME`), so later starts are fast.
- Uses the NVIDIA GPU in bfloat16 if PyTorch can see one, otherwise falls back to CPU in float32 (much slower).
  `GET /health` tells you which device is in use.

## Included Files
- `Dockerfile`: builds a `python:3.11-slim` image with PyTorch, Transformers and FastAPI.
- `docker-compose.yml`: service `ocria-nano`, port `11000:8000`, mounts `/srv/models/huggingface` and reserves all NVIDIA GPUs.
- `app.py`: the FastAPI application. It loads the model once at startup.
- `requirements.txt`: Python dependencies.
- `start_ocria.sh`: builds the image and starts the container in detached mode.
- `stop_ocria.sh`: stops and removes the container (the model cache in `/srv/models/huggingface` is kept).

## Requirements
- Docker with Docker Compose V2 (`docker compose`).
- An NVIDIA GPU with the NVIDIA Container Toolkit installed. `docker-compose.yml` reserves a GPU, so
  `docker compose up` fails on a host without one. To run on CPU only, delete the `deploy:` block in
  `docker-compose.yml`.
- Internet access on the first start, to download the model from Hugging Face.
- Several GB of free disk space for the image and the model cache.

## Build and Run
1. Unzip and enter the directory:
   ```bash
   unzip ocria-docker.zip
   cd ocria-docker
   chmod +x start_ocria.sh stop_ocria.sh
   ```
2. Build the image and start the container:
   ```bash
   ./start_ocria.sh
   ```
   This runs `docker compose up -d --build`. The first build installs PyTorch and can take several minutes.
3. Wait for the model to load (the first start also downloads it):
   ```bash
   docker compose logs -f          # wait for "Application startup complete"
   curl http://localhost:11000/health
   # {"status":"ok","device":"cuda"}
   ```
4. Stop it:
   ```bash
   ./stop_ocria.sh
   ```

To rebuild after changing `app.py` or `requirements.txt`, run `./start_ocria.sh` again.

## API
Interactive docs (Swagger UI): `http://localhost:11000/docs`

| Method | Path      | Description |
|--------|-----------|-------------|
| GET    | `/health` | Status and device (`cuda` or `cpu`) |
| POST   | `/ocr`    | OCR an uploaded image (multipart form) |

`POST /ocr` form fields:

| Field    | Required | Default | Description |
|----------|----------|---------|-------------|
| `file`   | yes      |         | Image file (PNG, JPG, WEBP...) |
| `prompt` | no       | `Extract all text from this image in Markdown format.` | Instruction sent to the model with the image |

Response:
```json
{"filename": "invoice.png", "text": "# ACME CLOUD SERVICES\n\nInvoice #INV-2026-884 ..."}
```

Examples:
```bash
# Default: all text as Markdown
curl -X POST http://localhost:11000/ocr -F "file=@invoice.png"

# Custom prompt
curl -X POST http://localhost:11000/ocr \
  -F "file=@invoice.png" \
  -F "prompt=Return only the invoice number, date and total as JSON."
```

Python:
```python
import requests
with open("invoice.png", "rb") as f:
    r = requests.post("http://localhost:11000/ocr", files={"file": f})
print(r.json()["text"])
```

## Notes
- Requests run one at a time on the model, and output is capped at 2048 new tokens. Very dense pages may be cut off.
- PDFs are not accepted directly; convert pages to images first (e.g. `pdftoppm -png doc.pdf page`).
- The model is loaded with `trust_remote_code=True`, which runs Python code from the model's Hugging Face repository.
- `/srv/models/huggingface/hub` holds the downloaded model (and other stacks' Hugging Face models): delete only its `models--...` folder to force a fresh download.
- To change the host port, edit `11000:8000` in `docker-compose.yml`.

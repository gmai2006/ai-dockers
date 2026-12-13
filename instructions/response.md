## 2026-12-12 — PaddleOCR Docker zip

### Response
Created `paddleocr-docker/` and `paddleocr_docker.zip`, following `dockhand/` as the template.
Zip contents: README.md, Dockerfile, docker-compose.yml, docker-compose.gpu.yml, app.py (FastAPI),
requirements.txt, start_docker.sh, stop_docker.sh.

- PaddleOCR has no built-in REST API in this setup, so a FastAPI service was added:
  `GET /health`, `POST /ocr` (multipart: file, lang, min_score) → text, per-line score and box.
- Port 11001 (11000 is used by ocria-docker). Models cached in the `paddleocr_models` volume.
- CPU by default. This host is aarch64 (DGX Spark) and PaddlePaddle has no aarch64 GPU wheel,
  so GPU mode (`./start_docker.sh --gpu`) is for x86_64 + NVIDIA only. GPU mode was NOT tested.
- Versions: paddlepaddle 3.2.2, paddleocr 3.8.0 (pulls PP-OCRv6 medium det/rec models).

### Verification (on this machine)
- `./start_docker.sh` built the image and started the container.
- `GET /health` → `{"status":"ok","device":"cpu","loaded_langs":["en"]}`
- `POST /ocr` with a generated test image → 
  `"text": "Hello PaddleOCR 2026\nInvoice #4521 Total: $99.50"` (scores 0.9996 / 0.9998), ~0.8 s.
- `POST /ocr` with a non-image file → `{"detail":"Unsupported or corrupt image file"}`
- `./stop_docker.sh` removed the container; the model volume was kept.

### Console messages (excerpt)
```
Successfully tagged paddleocr-api:latest
Container paddleocr Started
Creating model: ('PP-OCRv6_medium_det', None, None)
Creating model: ('PP-OCRv6_medium_rec', None, None)
PaddleOCR ready.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
UserWarning: No ccache found. (harmless)
PaddleOCR container stopped and removed (model volume 'paddleocr_models' is preserved).
```
-------------------------------------------------
## 2026-12-12 — Root .gitignore (no images / models / big files, zips allowed)

### Response
Created `/.gitignore` at the repo root. It ignores:
- Model weights and caches: `models/`, `hf_cache/`, `cache/`, `.cache/`, `blobs/`, `ollama/`, `huggingface/`,
  and `*.gguf *.safetensors *.bin *.pt *.pth *.ckpt *.onnx *.pdparams *.pdiparams *.pdmodel *.h5 *.npy *.pkl` etc.
- Images: `*.png *.jpg *.jpeg *.gif *.bmp *.tif(f) *.webp *.heic *.ico *.svg *.psd`
- Audio/video: `*.wav *.mp3 *.flac *.ogg *.m4a *.mp4 *.mkv *.mov *.webm *.avi`
- Docker image exports: `*.tar *.tar.gz *.tgz *.img *.iso *.qcow2`
- Runtime data: `*.db *.sqlite* *.log data/ volumes/`, plus `__pycache__/ *.pyc .venv/ node_modules/ dist/`
- `!*.zip` keeps every zip committable.

### Verification
- Files Git would track after the change: 116, total size 1.1M, including all 9 zip files.
- `testdata_llm_docker/models/` (18G blob) is now ignored by the root .gitignore.
- `narration_docker/models/` (15G blob) was already ignored by `narration_docker/.gitignore`.
- `git check-ignore`: `paddleocr_docker.zip` → kept by `!*.zip`; `x.png` → ignored by `*.png`.

### Console output (git status --ignored)
```
!! ai-cpu-stack/gateway/__pycache__/
!! narration_docker/api/__pycache__/
!! narration_docker/models/
!! qwen3_coder_docker/.env
!! testdata_llm_docker/models/
!! zammad_ticketing_docker/.env
!! zammad_ticketing_docker/secrets.env
!! zammad_ticketing_docker/tests/__pycache__/
```

### Notes
- `.env` / `secrets.env` are ignored only by the per-folder .gitignore files, not the root one.
- Nothing was committed.
-------------------------------------------------
## 2026-12-12 — Follow-up: secrets added to root .gitignore
Added `.env` and `secrets.env` to `/.gitignore` (section "Secrets"). Verified with `git check-ignore`:
`foo/.env` and `foo/secrets.env` → ignored by the root .gitignore; no `.env` files show in `git status`.
-------------------------------------------------
## 2026-12-12 — React test client for PaddleOCR

### Response
- Q: Does paddleocr-docker have a React test client like ai-cpu-stack's? A: No (only the FastAPI /docs page).
- Cloned `ai-cpu-stack/react-client-ai-gateway` (without its .git) to `paddleocr-docker/react-client-paddleocr/`
  and adapted it:
  - App.jsx rewritten for PaddleOCR: image upload or generated sample invoice, language select (15 PaddleOCR codes),
    min confidence, detected boxes drawn over the image (hover highlights the line), tabs Text (copy) / Lines
    (confidence colour-coded) / Raw JSON, health badge with device + loaded languages.
  - nginx.conf: `/api/*` → `http://paddleocr:8000/*`, resolved per request through Docker DNS so nginx starts
    even if PaddleOCR is down; upload limit 20M (matches the API).
  - docker-compose.client.yml: container `paddleocr-react-client`, port `${CLIENT_PORT:-3001}` (3000 is dockhand),
    joins external network `${PADDLEOCR_NETWORK:-paddleocr-docker_default}`.
  - start_client.sh / stop_client.sh, vite dev proxy → localhost:11001, title/package name, new README.md.
- paddleocr-docker/README.md gained a "React test client" section; `paddleocr_docker.zip` rebuilt (19 files).

### Verification
- `./start_client.sh` built the image (vite build + nginx) and started the container.
- `curl localhost:3001/` → 200
- `curl localhost:3001/api/health` → `{"status":"ok","device":"cpu","loaded_langs":["en"]}`
- `curl -X POST localhost:3001/api/ocr -F file=@test.png -F lang=en -F min_score=0.5` →
  `"text":"Hello PaddleOCR 2026\nInvoice #4521 Total: $99.50"`
- NOT verified: the page in a real browser (Chrome extension was not connected).

### Console messages (excerpt)
```
Status: Downloaded newer image for nginx:1.27-alpine
Successfully tagged paddleocr-react-client:latest
Container paddleocr-react-client Started
PaddleOCR test client is running at http://localhost:3001
Browser check: "Browser extension is not connected."
```

### Note
In the original `ai-cpu-stack/react-client-ai-gateway/react-client/nginx.conf`, `proxy_pass http://gateway:10000/`
uses the host port; inside the Docker network the gateway listens on 8080. Not changed.
-------------------------------------------------

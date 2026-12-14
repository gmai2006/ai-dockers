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
## 2026-12-13 — Current open-weight model list (llm.md)

### Response
- Wrote `/llm.md` (repo root): top models in 10 categories (coding, general LLM, summarization, image, video/"movie",
  STT, TTS, vision-language, embeddings, OCR). Each entry has the name (HF repo id), what it does, its strength, the
  memory it needs, and its license. A hardware guide (CPU / 24 / 48 / 80–96 GB / multi-GPU) is at the end.
- Memory: figures marked "card" are stated on the model card. All others are weights-only estimates (BF16 ≈ 2 GB per B
  params, FP8 ≈ 1, Q4 ≈ 0.6). MoE models need memory for all of their parameters.
- Ranking: AA Intelligence Index for LLMs, Open ASR Leaderboard WER for STT, and HF trending position plus model-card
  claims elsewhere.

### Sources (fetched 2026-12-13)
- HF trending: text-generation, code, coder search, text-to-image, image-to-image, text-to-video, image-to-video,
  automatic-speech-recognition, text-to-speech, summarization, image-text-to-text, feature-extraction, ocr search
- artificialanalysis.ai/models/open-source (top 11), arena.ai/leaderboard (lmarena redirect),
  huggingface.co/datasets/hf-audio/open-asr-leaderboard
- Model cards: Qwen4-35B-A3B, Kimi-K3.1-Pro, Qwen3-Coder-Next, GLM-5.3, Inkling-2-Mini, Qwen3-Embedding-8B, GLM-OCR,
  Unlimited-OCR-2, Qwen-Image-2.1, FLUX.2-klein-9B, Ideogram-4.6-dev, LTX-2.5, Wan2.2-TI2V-5B, cohere-transcribe-2.0,
  parakeet-tdt-0.6b-v3, Qwen3-ASR-1.7B, Qwen3-TTS-12Hz-1.7B-CustomVoice, VoxCPM2, OmniVoice, fish s2-pro

### Gaps / caveats
- These pages did not render (they are JS-only or need a token): the MTEB leaderboard, TTS-Arena-V2, and the
  open_asr_leaderboard Space (the dataset page was used instead). Rankings for TTS and embeddings are therefore not
  benchmark-based.
- arena.ai has no open-weights filter, and its top 15 are all proprietary.
- Conflicting figures: DeepSeek-V4.1-Flash is 552B on AA but 763B on the HF listing. Qwen4-35B-A3B is 35B on its card
  but 57B in the HF metadata (because of the n-gram embeddings). Cohere-transcribe-2.0 claims "#1" while the leaderboard
  dataset shows ARK-ASR-3B and MOSS lower in WER.
- Summarization has 9 entries, not 10. Gemma 4 31B and Qwen3.8-27B appear only as comparators on the Inkling card and
  were not verified on HF.
- Many license fields are n/s because those model cards were not opened.

### Console messages
- 4 parallel web-fetch subagents (LLM/coding, image/video, STT/TTS, summarization/VLM/embedding/OCR): all completed.
- lmarena.ai/leaderboard → 301 to arena.ai/leaderboard
- mteb/leaderboard, TTS-Arena-V2: "Refreshing" shell only; open_asr_leaderboard Space: API stub, needs HF token
- Write llm.md: "File created successfully"
-------------------------------------------------
## 2026-12-13 — llm.md update: machine translation + DGX Spark

### Response
- Added section 11, "Machine translation", to `/llm.md` with 10 models: Hy-MT3-30B-A3B, North-Small-Translate-1.0,
  translategemma-27b, Index-Translate-9B, plamo-3-translate-31b, Hy-MT3-7B, Hy-MT3-1.8B, translategemma-4b,
  sarvam-translate and nllb-200-3.3B. Notes on speech and simultaneous translation cover Hy-SimulMT and Index-Echo
  S2TT/S2ST.
- Added the section "NVIDIA DGX Spark (128 GB unified memory): what fits". It covers ~110–115 GB of usable memory,
  ~273 GB/s bandwidth (which favors low-active MoE models), NVFP4/FP8 support and the ARM64 Docker-image caveat. It
  includes a per-category table (fits on one / needs 2 Sparks / too big) and a suggested concurrent stack (~105 GB).
- Added a DGX Spark row to the quick hardware guide. I took "GTX Spark" in the request to mean the NVIDIA DGX Spark.

### Sources (fetched 2026-12-13)
- HF: translation trending, "translat" search, "mt" + text-generation search (this matched mostly MTP LLMs, so it was ignored)
- Model cards: tencent/Hy-MT3-30B-A3B, tencent/Hy-MT3-7B, google/translategemma-27b-it,
  CohereLabs/North-Small-Translate-1.0, IndexTeam/Index-Translate-9B, pfnet/plamo-3-translate-31b,
  sarvamai/sarvam-translate, facebook/nllb-200-3.3B
- HF Spaces search "translation leaderboard": only stale Spaces (2024–2025) with runtime errors, so no current WMT 2026
  leaderboard was found.

### Caveats
- The translation scores are self-reported and use different metrics (COMET-22, MetricX, WMT26 Judge), so they are not
  comparable across models.
- The Spark memory figures are estimates. The token-per-second figures are a bandwidth rule of thumb, not measurements.

### Console messages
- 1 web-fetch subagent (machine translation): completed, 8 cards and 3 listings read
- Edit llm.md: 2 edits applied (the third was a no-op: "old_string and new_string are exactly the same")
-------------------------------------------------
## 2026-12-14 — GLM-OCR Docker stack (glm-ocr-docker.zip)

### Response
- New folder `glm-ocr-docker/` and `glm-ocr-docker.zip` (19 files), modelled after ai-cpu-stack:
  - `glmocr-ollama`: `ollama/ollama`; pulls `glm-ocr` (~2.7 GB) into the volume `glmocr_ollama` on first start.
    The port is not exposed.
  - `glmocr-gateway`: `gateway/Dockerfile` (python:3.12-slim) + `main.py` (FastAPI) on host port 11002. Endpoints:
    `/health`, `/v1/tasks`, `/v1/ocr` (image or PDF; task text/table/formula/figure; pages; dpi), `/v1/extract`
    (fills a JSON template). PDF pages are rendered with PyMuPDF; images are scaled down to `MAX_IMAGE_SIDE`.
  - `glmocr-react-client`: Vite + nginx on host port 3002; `/api/*` → `gateway:8080`. It has an upload or sample
    invoice, a task picker, JSON-template presets, PDF pages and DPI, and tabs Preview (sandboxed HTML table) /
    Text / Pages / Raw JSON.
  - `docker-compose.yml`, `docker-compose.gpu.yml`, `start_docker.sh` (auto-detects the GPU; `--gpu` / `--cpu`),
    `stop_docker.sh`, `README.md`.
- Findings while testing:
  - CPU mode is very slow on this machine. llama.cpp used 20 threads across mixed X925/A725 cores, and generation ran
    at 0.75 tok/s. I added `NUM_THREAD` (default 10), which gave ~11 tok/s. The vision encoder is still slow on CPU
    (~5–7 tok/s, 80 s per small image and ~255 s per PDF page).
  - `docker info` shows no `nvidia` runtime, but the NVIDIA Container Toolkit's CDI devices work
    (`--gpus all` and `--device nvidia.com/gpu=all` both show the RTX Spark N1X). So start_docker.sh uses the GPU
    when it is available.

### Verification (GPU mode, the stack is running now)
- `/health` → `{"status":"ok","model":"glm-ocr","ollama":"up","model_ready":true,"model_loaded":true,"device":"gpu"}`
- `text` on a 900×420 invoice → correct text (68 s, including model load)
- `table` → correct `<table>` with thead/tbody/tfoot (5.5 s)
- 2-page PDF at 200 dpi → both pages read (~16 s per page). Page 2 omitted the "Page two:" prefix.
- `/v1/extract` through the client proxy (:3002/api) → `{"vendor":"ACME CLOUD SERVICES","invoice_number":"INV-2026-884","invoice_date":"2026-12-13","total":1515.0}`, valid_json true (2.4 s)
- Error cases: unknown task, pages out of range, and invalid schema JSON each return a clear 400 message.
- `curl localhost:3002/` → 200
- NOT verified: the page in a real browser ("Browser extension is not connected").

### Console messages (excerpt)
```
Container glmocr-ollama Started / glmocr-gateway Started / glmocr-react-client Started
[GIN] ... 200 | 43.88s | POST "/api/pull"   (model download)
CPU, 20 threads: eval time = 111208.91 ms / 84 tokens (0.75 tokens per second)
CPU, 10 threads: eval time = 11754.93 ms / 136 tokens (11.48 tokens per second)
CPU, PDF page:   prompt eval time = 256800.03 ms / 1276 tokens (4.97 tokens per second)
GPU 0: NVIDIA RTX Spark N1X (6144-core Blackwell RTX GPU)
Mode: GPU (Ollama runs GLM-OCR on the NVIDIA GPU).
Two earlier test runs failed with 502 / empty replies because I restarted the gateway mid-request (expected).
```
-------------------------------------------------

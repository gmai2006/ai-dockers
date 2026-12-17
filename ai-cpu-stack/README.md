# AI CPU Stack — Unified CPU AI Gateway

A self-hosted, **CPU-only** AI stack exposed through a single FastAPI service (`gateway/main.py`,
"Unified CPU AI Gateway" v1.3.0). One REST API fronts several local AI engines, so client apps
never talk to the individual models directly.

| Container     | Image / code                                  | Role                                                         |
|---------------|-----------------------------------------------|--------------------------------------------------------------|
| `ai-gateway`  | `./gateway` (FastAPI + Uvicorn)               | The public API. Also runs RapidOCR, PyMuPDF and CLIP in-process |
| `ai-ollama`   | `ollama/ollama` (model `qwen2.5:7b`)          | LLM: summarization, translation, JSON extraction, chat (all three apps) |
| `ai-speaches` | `speaches` CPU (`Systran/faster-whisper-medium`) | Speech-to-text                                            |
| `ai-kokoro`   | `kokoro-fastapi-cpu` (Kokoro-82M ONNX)        | Text-to-speech                                               |

Models that run inside the gateway itself:

- **RapidOCR** (ONNX Runtime) — text detection and recognition in images and scanned PDF pages
- **PyMuPDF** — native PDF text and HTML extraction
- **CLIP ViT-B/32** (`openai/clip-vit-base-patch32`) — zero-shot image classification; weights are
  downloaded when the Docker image is built, so it works offline

## Features

The gateway provides **9 AI features**, plus an **OpenAI-compatible pass-through** (2 endpoints) and a
**health check** — 12 endpoints in total.

| # | Feature                               | Method & URI                    | Input                      | Backend                    |
|---|---------------------------------------|---------------------------------|----------------------------|----------------------------|
| 1 | Text summarization                    | `POST /v1/summarize`            | JSON                       | Ollama                     |
| 2 | Translation                           | `POST /v1/translate`            | JSON                       | Ollama                     |
| 3 | Speech-to-text (STT)                  | `POST /v1/stt`                  | multipart (audio file)     | Speaches / faster-whisper  |
| 4 | Text-to-speech (TTS)                  | `POST /v1/tts`                  | JSON → audio bytes         | Kokoro                     |
| 5 | PDF to HTML (with OCR fallback)       | `POST /v1/pdf-to-html`          | multipart (PDF)            | PyMuPDF + RapidOCR         |
| 6 | OCR on an image                       | `POST /v1/ocr`                  | multipart (image)          | RapidOCR                   |
| 7 | Zero-shot image classification        | `POST /v1/classify-image`       | multipart (image)          | CLIP                       |
| 8 | Structured JSON entity extraction     | `POST /v1/extract-entities`     | JSON                       | Ollama (schema-constrained) |
| 9 | Unified document processing pipeline  | `POST /v1/process-document`     | multipart (PDF or image)   | PyMuPDF + RapidOCR + CLIP + Ollama |
| – | OpenAI-compatible transcription       | `POST /v1/audio/transcriptions` | OpenAI request, unchanged  | Speaches                   |
| – | OpenAI-compatible chat completions    | `POST /v1/chat/completions`     | OpenAI request, unchanged  | Ollama                     |
| – | Health check                          | `GET /health`                   | –                          | –                          |

## Running the stack

```bash
./start_ollama.sh      # docker compose up -d --build
./stop_ollama.sh       # docker compose down
```

The first start pulls `qwen2.5:7b` (about 4.7 GB) into `/srv/models/ollama`, and speaches downloads
`faster-whisper-medium` (about 1.5 GB) into `/srv/models/huggingface/hub` on the first transcription, which takes a while.

### Model folder (`/srv/models`, shared with the other AI stacks)

Like `../gpt-oss-120b`, the models live on the host in `/srv/models`, not in Docker volumes, so a rebuild or
`docker compose down -v` never deletes them and every stack reuses the same copy:

| Host folder                  | Mounted in                     | Holds |
|------------------------------|--------------------------------|-------|
| `/srv/models/ollama`            | `ai-ollama` (`/root/.ollama/models`); also `vision-ollama`, `chat-ollama`, `glmocr-ollama`, `narration-ollama`, `testdata-ollama` | One Ollama store: `qwen2.5:7b`, `qwen2.5vl:3b`, ... (a model pulled by one stack is there for all) |
| `/srv/models/huggingface/hub`   | `ai-speaches`                  | `models--Systran--faster-whisper-medium` |

`start_ollama.sh` creates the folders (so they are yours, not root's). Set `MODELS_DIR` to use another folder.
Every Ollama container runs with `OLLAMA_NOPRUNE=1`: with a shared store, a server that prunes on start
could delete the blobs another one is still downloading. Remove a model with
`docker exec ai-ollama ollama rm <model>`. CLIP (in the gateway image) and the Kokoro voices (in the
`kokoro-fastapi-cpu` image) ship inside their images.

The models match the Legislative app (draft minutes and captions). On CPU `qwen2.5:7b` is about twice as slow as
the 3b model and needs about 6 GB of RAM while loaded (`OLLAMA_KEEP_ALIVE=-1` keeps it loaded); whisper-medium
is about 2-3 times slower than small. For a smaller machine: `LLM_MODEL=qwen2.5:3b STT_MODEL=Systran/faster-whisper-small ./start_ollama.sh`.

### Base URLs

| From                                        | Base URL                    |
|---------------------------------------------|-----------------------------|
| The host machine                            | `http://localhost:10000`    |
| Other containers on the `loveland-shared` network | `http://ai-gateway:8080` |

Interactive API docs generated by FastAPI:

- Swagger UI: <http://localhost:10000/docs>
- ReDoc: <http://localhost:10000/redoc>
- OpenAPI schema: <http://localhost:10000/openapi.json>

### Configuration (environment variables on `gateway`)

| Variable          | Default in compose               | Purpose                      |
|-------------------|----------------------------------|------------------------------|
| `OLLAMA_BASE_URL` | `http://ollama:11434`            | Ollama endpoint              |
| `STT_BASE_URL`    | `http://speaches:8000`           | Speaches endpoint            |
| `TTS_BASE_URL`    | `http://kokoro-tts:8880`         | Kokoro endpoint              |
| `LLM_MODEL`       | `qwen2.5:7b`                     | Ollama model for all LLM tasks (also pulled by `ollama`) |
| `EXTRA_MODELS`    | (none)                           | (on `ollama`) more models to pull, space-separated, for an app that names another model in `/v1/chat/completions` |
| `MODELS_DIR`      | `/srv/models`                       | (on `ollama`, `speaches`) the shared host model folder |
| `STT_MODEL`       | `Systran/faster-whisper-medium`  | Whisper model for STT (also speaches' default) |
| `OMP_NUM_THREADS` | `4`                              | CPU threads for in-process models |
| `OLLAMA_CONTEXT_LENGTH` | `16384`                  | (on `ollama`) context window; Legislative draft minutes send long transcript chunks |

`LLM_MODEL`, `EXTRA_MODELS` and `STT_MODEL` can be set in the shell or a `.env` file next to `docker-compose.yml`;
the `ollama` and `speaches` services read the same values.

## Endpoint reference

All examples use `BASE=http://localhost:10000`.

### 1. Summarize — `POST /v1/summarize`

| Field         | Type   | Default | Notes                       |
|---------------|--------|---------|-----------------------------|
| `text`        | string | —       | Required                    |
| `max_bullets` | int    | `5`     | Maximum bullet points       |

```bash
curl -X POST $BASE/v1/summarize -H 'Content-Type: application/json' \
  -d '{"text": "Long article text ...", "max_bullets": 3}'
```

Response: `{"summary": "- ...\n- ...", "model": "qwen2.5:7b"}`

### 2. Translate — `POST /v1/translate`

| Field             | Type   | Default         |
|-------------------|--------|-----------------|
| `text`            | string | required        |
| `target_language` | string | required        |
| `source_language` | string | `"auto-detect"` |

```bash
curl -X POST $BASE/v1/translate -H 'Content-Type: application/json' \
  -d '{"text": "Hello, how are you?", "target_language": "Spanish"}'
```

Response: `{"translated_text": "Hola, ¿cómo estás?", "target_language": "Spanish"}`

### 3. Speech-to-text — `POST /v1/stt`

Multipart form fields: `file` (audio, required), `language` (optional ISO code, e.g. `en`; auto-detected
if omitted).

```bash
curl -X POST $BASE/v1/stt -F file=@meeting.wav -F language=en
```

Returns Whisper's `verbose_json`: `text`, detected `language`, `duration`, `segments`, …

### 4. Text-to-speech — `POST /v1/tts`

| Field             | Type   | Default      | Notes                                |
|-------------------|--------|--------------|--------------------------------------|
| `text`            | string | required     |                                      |
| `voice`           | string | `"af_heart"` | Any Kokoro voice                     |
| `speed`           | float  | `1.0`        |                                      |
| `response_format` | string | `"mp3"`      | e.g. `mp3`, `wav`, `opus`, `flac`    |

```bash
curl -X POST $BASE/v1/tts -H 'Content-Type: application/json' \
  -d '{"text": "Welcome to the meeting.", "voice": "af_heart"}' -o speech.mp3
```

Returns raw audio bytes (`audio/mpeg` for mp3).

### 5. PDF to HTML — `POST /v1/pdf-to-html`

Converts each page to HTML. Pages with fewer than `min_text_chars` of native text are treated as scanned
and rendered with RapidOCR, with each text line absolutely positioned.

| Form field        | Type | Default | Notes                                           |
|-------------------|------|---------|-------------------------------------------------|
| `file`            | PDF  | —       | Required; filename must end in `.pdf`           |
| `preserve_layout` | bool | `true`  | `true` = PyMuPDF `html`, `false` = `xhtml`      |
| `force_ocr`       | bool | `false` | OCR every page                                  |
| `min_text_chars`  | int  | `25`    | Threshold below which a page is OCR'd           |
| `ocr_dpi`         | int  | `200`   | Render resolution for OCR                       |

```bash
curl -X POST $BASE/v1/pdf-to-html -F file=@report.pdf -o report.html -D -
```

Returns `text/html`. Each page is a `<section class="pdf-page" data-page="N" data-source="native|rapidocr">`.
Response headers: `X-Total-Pages`, `X-OCR-Fallback-Pages`.

### 6. OCR — `POST /v1/ocr`

```bash
curl -X POST $BASE/v1/ocr -F file=@receipt.jpg
```

```json
{
  "text": "line 1\nline 2",
  "blocks": [{"text": "line 1", "confidence": 0.98, "bbox": [[x,y],[x,y],[x,y],[x,y]]}],
  "inference_seconds": 0.42
}
```

### 7. Classify image — `POST /v1/classify-image`

| Form field            | Default          | Notes                                                    |
|-----------------------|------------------|----------------------------------------------------------|
| `file`                | —                | Required image                                           |
| `labels`              | built-in list    | Comma-separated, at least 2                              |
| `hypothesis_template` | `"a photo of {}"`| Prompt each label is inserted into                       |

Built-in labels: invoice, receipt, legal contract, resume, ID card/passport, financial report,
handwritten note.

```bash
curl -X POST $BASE/v1/classify-image -F file=@pic.jpg -F labels="a cat,a dog,a car"
```

Response: `{"model": "openai/clip-vit-base-patch32", "predictions": [{"label": "a cat", "confidence": 0.91}, ...]}`
(sorted by confidence).

### 8. Extract entities — `POST /v1/extract-entities`

| Field         | Type   | Default         | Notes                                          |
|---------------|--------|-----------------|------------------------------------------------|
| `text`        | string | required        |                                                |
| `json_schema` | object | default schema  | JSON Schema the output must match              |
| `doc_type`    | string | `null`          | Hint passed to the LLM, e.g. `"invoice"`       |

The default schema extracts `document_title`, `vendor_or_sender`, `recipient`, `document_date`,
`reference_number`, `total_amount`, `currency`, `key_entities`. Missing fields are `null`.

```bash
curl -X POST $BASE/v1/extract-entities -H 'Content-Type: application/json' \
  -d '{"text": "Invoice #123 from Acme Corp, total $450.00, dated 2026-11-02", "doc_type": "invoice"}'
```

Response: `{"model": "qwen2.5:7b", "entities": {...}}`

### 9. Process document — `POST /v1/process-document`

End-to-end pipeline for a PDF or image:

1. Extract text (native PDF text, RapidOCR for scanned pages or images)
2. Classify the document type with CLIP (from the first page)
3. Extract structured JSON fields with Ollama
4. Summarize with Ollama

| Form field          | Default        | Notes                                           |
|---------------------|----------------|-------------------------------------------------|
| `file`              | —              | PDF, PNG, JPG or WEBP                           |
| `labels`            | built-in list  | Comma-separated document types for CLIP         |
| `json_schema`       | default schema | JSON Schema **as a string**                     |
| `extract_entities`  | `true`         |                                                 |
| `include_summary`   | `true`         |                                                 |
| `max_bullets`       | `5`            |                                                 |
| `force_ocr`         | `false`        |                                                 |
| `min_text_chars`    | `25`           |                                                 |
| `ocr_dpi`           | `200`          |                                                 |
| `max_context_chars` | `12000`        | Text sent to the LLM is truncated to this       |

```bash
curl -X POST $BASE/v1/process-document -F file=@invoice.pdf -F max_bullets=3
```

Response keys: `filename`, `file_type`, `classification` (`top_label`, `confidence`, `all_scores`),
`extraction` (`total_pages`, `pages`, `truncated_for_llm`, `text`), `structured_entities`, `summary`.

### OpenAI-compatible pass-through

For apps that already speak the OpenAI API. The request body is streamed unchanged to the upstream
service and the upstream status and body are returned as-is (502 if the upstream is unreachable).

- `POST /v1/audio/transcriptions` → Speaches (no read timeout, for long recordings)
- `POST /v1/chat/completions` → Ollama (30-minute timeout)

```bash
curl -X POST $BASE/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model": "qwen2.5:7b", "messages": [{"role": "user", "content": "Say hi"}]}'

curl -X POST $BASE/v1/audio/transcriptions \
  -F file=@clip.mp3 -F model=Systran/faster-whisper-medium
```

With the OpenAI Python SDK: `OpenAI(base_url="http://localhost:10000/v1", api_key="unused")`.

### Health — `GET /health`

```bash
curl $BASE/health   # {"status": "ok"}
```

## React test console

`react-client-ai-gateway/` holds a browser UI for trying the endpoints. Start the backend stack first
(it creates the `ai-cpu-stack_default` network), then:

```bash
cd react-client-ai-gateway && ./start_client.sh   # http://localhost:3000
```

## Known issues

- The pass-through endpoints use the model the client names, so that model must be pulled in `ai-ollama`
  (`LLM_MODEL` or `EXTRA_MODELS`). The CMS (`CMS_AI_MODEL`, `CMS_MT_MODEL`) names `qwen2.5:7b`, like the others.

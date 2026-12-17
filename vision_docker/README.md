# Vision Docker: local vision model for photo type suggestion

A self-hosted, **CPU-only** vision language model behind a small FastAPI gateway. It replaces the 311 app's own
`resident-ollama` container (compose profile `vision`, todo G7.1): the app now calls this stack instead.

| Container        | Image / code                         | Role                                                          |
|------------------|--------------------------------------|---------------------------------------------------------------|
| `vision-gateway` | `./gateway` (FastAPI + Uvicorn)      | The public API, plus a pass-through of Ollama's `/api/chat`   |
| `vision-ollama`  | `ollama/ollama` (model `qwen2.5vl:3b`) | The vision language model                                   |

The photo is processed in memory and never stored. Ollama publishes no port; only the gateway does.

## Model

`VISION_MODEL` (default **`qwen2.5vl:3b`**, about 3.2 GB) is pulled on the first start into the
shared model folder `/srv/models/ollama` (one Ollama store for every stack, see `../ai-cpu-stack/README.md`). It is the model the 311 test stack has used, and it returns schema-valid JSON on CPU.
The 311 app's earlier default `gemma4` was never pulled on this machine. Any Ollama vision model works:

```bash
VISION_MODEL=gemma3:4b ./start_vision.sh
```

Then set the same name in the app (`PHOTO_SUGGESTIONS_MODEL`).

## Running the stack

```bash
./start_vision.sh      # docker compose up -d --build, then wait until the model is pulled
./stop_vision.sh       # docker compose down (the model stays in /srv/models/ollama)
```

The first start downloads the model, which takes a while. On CPU the first request takes about 50 s
(model load + image); later requests are faster while the model stays loaded (`OLLAMA_KEEP_ALIVE`, default 10m).

### Base URLs

| From                                               | Base URL                       |
|----------------------------------------------------|--------------------------------|
| The host machine                                   | `http://localhost:10010`       |
| Other containers on the `loveland-shared` network  | `http://vision-gateway:8080`   |

Swagger UI: <http://localhost:10010/docs>

### Configuration (environment variables)

| Variable            | Default                 | Purpose                                     |
|---------------------|-------------------------|---------------------------------------------|
| `VISION_MODEL`      | `qwen2.5vl:3b`          | The Ollama vision model (pulled and served) |
| `OLLAMA_BASE_URL`   | `http://ollama:11434`   | Ollama endpoint (gateway)                   |
| `OLLAMA_TIMEOUT`    | `300`                   | Seconds to wait for Ollama                  |
| `OLLAMA_KEEP_ALIVE` | `10m`                   | How long the model stays loaded             |
| `MAX_IMAGE_MB`      | `8`                     | Largest photo accepted                      |

## Endpoints

All examples use `BASE=http://localhost:10010`.

| Method & URI              | Input                                         | Output                                      |
|---------------------------|-----------------------------------------------|---------------------------------------------|
| `GET /health`             | –                                             | `status` (`ok`/`pulling`), `model`, `model_ready` |
| `POST /v1/describe-image` | multipart `file`, optional `prompt`, `model`  | `description`, `model`, `latency_ms`        |
| `POST /v1/suggest-type`   | multipart `file`, `types` (JSON list), optional `max_suggestions` (3), `model` | `suggestions` [{`code`, `confidence`}], `model`, `latency_ms` |
| `POST /api/chat`          | Ollama request, unchanged                     | Ollama answer (used by the 311 app)         |
| `GET /api/tags`           | –                                             | Installed models                            |

```bash
curl -s $BASE/health
curl -s -X POST $BASE/v1/describe-image -F file=@pothole.jpg
curl -s -X POST $BASE/v1/suggest-type -F file=@pothole.jpg \
  -F 'types=[{"code":"POTHOLE","name":"Pothole"},{"code":"GRAFFITI","name":"Graffiti"}]'
```

`/v1/suggest-type` uses the same prompt and JSON schema as the 311 app's `PhotoSuggestionService`: only the
listed codes can come back, best first.

## React test client

```bash
cd react-client-vision
./start_client.sh      # http://localhost:3010 (needs the stack running)
./stop_client.sh
```

Pick a photo, then "Suggest request type" (edit the type list) or "Describe image". For `npm run dev` the Vite
proxy sends `/api` to `http://localhost:10010`.

## Used by

**311 Resident Services** (todo G7.1, photo to request type, stage 2):

| Setting                         | Value                          |
|---------------------------------|--------------------------------|
| `PHOTO_SUGGESTIONS_OLLAMA_URL`  | `http://vision-gateway:8080` (container) or `http://localhost:10010` (host-run API) |
| `PHOTO_SUGGESTIONS_MODEL`       | `qwen2.5vl:3b`                 |
| `PHOTO_SUGGESTIONS_CLIP_URL`    | stage 1, CLIP in `../ai-cpu-stack` (`http://ai-gateway:8080`) |

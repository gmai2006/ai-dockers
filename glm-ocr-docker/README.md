# GLM-OCR Docker stack

Self-hosted **zai-org/GLM-OCR** (0.9B document-OCR model, MIT license; #1 on OmniDocBench v1.5 per its card)
behind a FastAPI gateway, with a React test page. The layout follows `ai-cpu-stack`: a gateway in front of a
model server, plus a React client.

| Container             | Image / code                    | Role                                                          | Host port |
|-----------------------|---------------------------------|---------------------------------------------------------------|-----------|
| `glmocr-ollama`       | `ollama/ollama` (model `glm-ocr`, ~2.7 GB) | Runs GLM-OCR. The model is pulled on first start (into the shared `/srv/models/ollama`) | not exposed |
| `glmocr-gateway`      | `./gateway` (FastAPI + PyMuPDF) | Public API: images and PDFs, tasks, JSON extraction           | `11002`   |
| `glmocr-react-client` | `./react-client` (Vite + nginx) | Test page. nginx proxies `/api/*` to `gateway:8080`           | `3002`    |

## Start / stop
```bash
./start_docker.sh          # auto: uses the NVIDIA GPU if Docker can see one, else CPU
./start_docker.sh --gpu    # require the GPU (adds docker-compose.gpu.yml)
./start_docker.sh --cpu    # force CPU
./stop_docker.sh           # stops everything; the model stays in `/srv/models/ollama`
```
First start: `docker logs -f glmocr-ollama` shows the model download.

- Test page: http://localhost:3002
- Swagger:   http://localhost:11002/docs
- Health:    http://localhost:11002/health

## API
| Method & path      | Form fields | Returns |
|--------------------|-------------|---------|
| `GET /health`      | – | `status`, `ollama` up/down, `model_ready`, `model_loaded`, `device` (cpu/gpu) |
| `GET /v1/tasks`    | – | Task names and their prompts |
| `POST /v1/ocr`     | `file` (image or PDF), `task` = `text` \| `table` \| `formula` \| `figure`, `pages` (PDF, e.g. `1-3,5`), `dpi` (PDF, default 200) | `text` (all pages; each page after the first is marked `<!-- page N -->`), plus `pages[]` with the text, image size, tokens and time for each page |
| `POST /v1/extract` | `file`, `schema` (a JSON template with empty values), `page` (PDF), `dpi` | `data` (the parsed JSON), `valid_json`, `raw` |

Prompts come from the model card: `Text Recognition:`, `Table Recognition:`, `Formula Recognition:`,
`Figure Recognition:`. For extraction the gateway sends `请按下列JSON格式输出图中信息:` followed by your template.
Tables come back as HTML; formulas come back as LaTeX.

```bash
curl -X POST localhost:11002/v1/ocr -F file=@invoice.png -F task=table
curl -X POST localhost:11002/v1/ocr -F file=@doc.pdf -F task=text -F pages=1-2
curl -X POST localhost:11002/v1/extract -F file=@invoice.png \
     -F 'schema={"vendor":"","invoice_number":"","invoice_date":"","total":""}'
```

## Test page (React)
- Upload an image or PDF, or click **Use sample invoice image** to generate a test invoice with a table and a formula.
- Pick a task. For **Information Extraction** you can edit the JSON template; there are presets for Invoice,
  ID card (the model card's example) and Receipt.
- For a PDF, set the pages and the render DPI.
- Result tabs:
  - **Preview**: HTML tables are rendered in a sandboxed iframe with scripts disabled.
  - **Text**: the raw output, with a copy button.
  - **Pages**: tokens and time per page.
  - **Raw JSON**: the full API response.
- The header badge shows whether the stack is online, the model, and the device (cpu/gpu).

Local development without Docker: `cd react-client && npm install && npm run dev`. Vite proxies `/api` to `localhost:11002`.

## Settings (environment variables for `start_docker.sh` / compose)
| Variable         | Default   | Description |
|------------------|-----------|-------------|
| `GATEWAY_PORT`   | `11002`   | Host port of the API (`11001` is paddleocr-docker) |
| `CLIENT_PORT`    | `3002`    | Host port of the test page (`3000` is dockhand, `3001` is the paddleocr client) |
| `OCR_MODEL`      | `glm-ocr` | Ollama tag. `glm-ocr:q8_0` (1.8 GB) is smaller; `glm-ocr:bf16` is the same as latest |
| `MAX_IMAGE_SIDE` | `2048`    | Larger images and PDF pages are scaled down to this, which means fewer vision tokens and faster runs |
| `MAX_PDF_PAGES`  | `10`      | Maximum pages per request |
| `NUM_THREAD`     | `10`      | CPU threads for llama.cpp; `0` means all cores. See the performance notes |

## Performance (measured on the NVIDIA RTX Spark N1X, aarch64, 2026-12-13)
| Request | GPU | CPU (`--cpu`) |
|---|---|---|
| 900×420 invoice, `table` | 5.5 s | 80–105 s |
| 900×420 invoice, `extract` | 2.4 s | 78 s |
| PDF page at 1447×2048 (200 dpi) | ~16 s per page | ~255 s per page (at 100 dpi) |
| First request after start (loads the model) | +~60 s | – |

On the CPU the vision encoder dominates, at about 5–7 prompt tokens/s. Use the GPU for real work.
`NUM_THREAD` matters on CPU. With all 20 cores (10× Cortex-X925 + 10× Cortex-A725) generation ran at
0.75 tokens/s, against about 11 tokens/s with 10 threads, because every thread waits for the slowest core.

## Notes
- The machine is arm64. Every image used here is multi-arch: `ollama/ollama`, `python:3.12-slim-bookworm`,
  `node:20-alpine` and `nginx:1.27-alpine`.
- GPU access uses the NVIDIA Container Toolkit (CDI). `docker-compose.gpu.yml` is equivalent to `docker run --gpus all`.
- GLM-OCR's own SDK (`pip install glmocr`) adds PP-DocLayoutV3 layout detection and parallel OCR of each region, for
  full-document Markdown. That SDK targets a vLLM or SGLang server, which this stack does not include. This stack
  sends each whole page to the model.

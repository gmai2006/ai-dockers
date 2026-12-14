"""GLM-OCR Gateway: a FastAPI front end for zai-org/GLM-OCR served by Ollama.

Endpoints
  GET  /health        gateway status, plus whether Ollama is up and has the model
  GET  /v1/tasks      supported OCR tasks and their prompts
  POST /v1/ocr        image or PDF -> text / table / formula / figure recognition
  POST /v1/extract    image or PDF page -> JSON filled in following a schema you give
"""

import base64
import io
import json
import os
import re
import time
from typing import Any, Optional

import pymupdf as fitz
import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
OCR_MODEL = os.getenv("OCR_MODEL", "glm-ocr")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
MAX_IMAGE_SIDE = int(os.getenv("MAX_IMAGE_SIDE", "2048"))  # downscale larger images (fewer vision tokens)
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "10"))
NUM_CTX = int(os.getenv("NUM_CTX", "16384"))
NUM_PREDICT = int(os.getenv("NUM_PREDICT", "4096"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "600"))
# CPU threads for Ollama/llama.cpp. 0 = Ollama's default (all cores). On CPUs with mixed big/little cores
# (e.g. DGX Spark: 10x Cortex-X925 + 10x Cortex-A725), or when other jobs use the CPU, all cores is very
# slow: every thread waits for the slowest. Use about the number of fast cores (10 on a DGX Spark).
NUM_THREAD = int(os.getenv("NUM_THREAD", "10"))

# Prompts as given on the GLM-OCR model card (Figure Recognition comes from the Ollama library page)
TASKS = {
    "text": "Text Recognition:",
    "table": "Table Recognition:",
    "formula": "Formula Recognition:",
    "figure": "Figure Recognition:",
}
# Information extraction: the model card's prompt prefix, followed by the JSON template to fill in
EXTRACT_PREFIX = "请按下列JSON格式输出图中信息:"

app = FastAPI(
    title="GLM-OCR Gateway",
    version="1.0.0",
    description=f"OCR with zai-org/GLM-OCR (Ollama model `{OCR_MODEL}`). Images and PDFs.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ---------- helpers ----------

async def _read_upload(file: UploadFile) -> bytes:
    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file.")
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File larger than {MAX_UPLOAD_MB} MB.")
    return data


def _is_pdf(file: UploadFile, data: bytes) -> bool:
    return data[:5] == b"%PDF-" or (file.content_type or "") == "application/pdf"


def _parse_pages(spec: Optional[str], count: int) -> list[int]:
    """'1-3,5' -> [0, 1, 2, 4] (0-based). Empty -> all pages, capped at MAX_PDF_PAGES."""
    if not spec or not spec.strip():
        pages = list(range(count))
    else:
        pages = []
        for part in spec.split(","):
            part = part.strip()
            if not part:
                continue
            m = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", part)
            if not m:
                raise HTTPException(400, f"Bad page range '{part}'. Use e.g. 1-3,5")
            a = int(m.group(1))
            b = int(m.group(2) or a)
            if a < 1 or b < a:
                raise HTTPException(400, f"Bad page range '{part}'.")
            pages.extend(p - 1 for p in range(a, b + 1) if p <= count)
        pages = sorted(set(pages))
        if not pages:
            raise HTTPException(400, f"No pages selected (the document has {count}).")
    if len(pages) > MAX_PDF_PAGES:
        raise HTTPException(400, f"Too many pages ({len(pages)}); the limit is {MAX_PDF_PAGES}. Use 'pages'.")
    return pages


def _image_to_png_b64(img: Image.Image) -> tuple[str, list[int]]:
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    w, h = img.size
    scale = MAX_IMAGE_SIDE / max(w, h)
    if scale < 1:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode(), list(img.size)


def _load_images(file: UploadFile, data: bytes, pages: Optional[str], dpi: int) -> list[dict[str, Any]]:
    """Returns [{page, b64, size}] for an image (one entry) or the selected PDF pages."""
    if _is_pdf(file, data):
        try:
            doc = fitz.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise HTTPException(400, f"Cannot open PDF: {exc}")
        out = []
        with doc:
            for idx in _parse_pages(pages, doc.page_count):
                pix = doc[idx].get_pixmap(dpi=dpi, alpha=False)
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                b64, size = _image_to_png_b64(img)
                out.append({"page": idx + 1, "b64": b64, "size": size})
        return out
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        raise HTTPException(400, "Unsupported file: upload an image (PNG/JPG/WEBP/TIFF/BMP) or a PDF.")
    b64, size = _image_to_png_b64(img)
    return [{"page": 1, "b64": b64, "size": size}]


async def _ollama_ocr(prompt: str, image_b64: str, fmt: Optional[str] = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": OCR_MODEL,
        "messages": [{"role": "user", "content": prompt, "images": [image_b64]}],
        "stream": False,
        "keep_alive": -1,
        "options": {"temperature": 0, "num_ctx": NUM_CTX, "num_predict": NUM_PREDICT},
    }
    if NUM_THREAD > 0:
        payload["options"]["num_thread"] = NUM_THREAD
    if fmt:
        payload["format"] = fmt
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            resp = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload)
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Ollama is unreachable at {OLLAMA_BASE_URL}: {exc!r}")
    if resp.status_code == 404 and "not found" in resp.text:
        raise HTTPException(503, f"Model '{OCR_MODEL}' is not in Ollama yet (it is pulled on first start). "
                                 "Check: docker logs -f glmocr-ollama")
    if resp.status_code >= 400:
        raise HTTPException(502, f"Ollama error {resp.status_code}: {resp.text[:500]}")
    body = resp.json()
    return {
        "text": (body.get("message") or {}).get("content", "").strip(),
        "prompt_tokens": body.get("prompt_eval_count"),
        "output_tokens": body.get("eval_count"),
    }


def _strip_fences(text: str) -> str:
    m = re.search(r"```(?:json|markdown|html|latex)?\s*\n(.*?)```", text, re.S)
    return m.group(1).strip() if m else text.strip()


def _parse_json(text: str) -> Optional[Any]:
    candidate = _strip_fences(text)
    for attempt in (candidate, candidate[candidate.find("{"): candidate.rfind("}") + 1]):
        try:
            return json.loads(attempt)
        except (ValueError, TypeError):
            continue
    return None


# ---------- endpoints ----------

@app.get("/health")
async def health():
    info: dict[str, Any] = {"status": "ok", "model": OCR_MODEL, "ollama_url": OLLAMA_BASE_URL}
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            tags = (await client.get(f"{OLLAMA_BASE_URL}/api/tags")).json()
            names = [m.get("name", "") for m in tags.get("models", [])]
            info["ollama"] = "up"
            info["model_ready"] = any(n == OCR_MODEL or n.startswith(OCR_MODEL + ":") for n in names)
            try:
                ps = (await client.get(f"{OLLAMA_BASE_URL}/api/ps")).json()
                loaded = [m for m in ps.get("models", []) if m.get("name", "").startswith(OCR_MODEL)]
                info["model_loaded"] = bool(loaded)
                if loaded:
                    info["device"] = "gpu" if loaded[0].get("size_vram", 0) > 0 else "cpu"
            except Exception:
                pass
    except Exception as exc:
        info.update(status="degraded", ollama="down", model_ready=False, error=repr(exc))
    if info.get("ollama") == "up" and not info.get("model_ready"):
        info["status"] = "degraded"
    return info


@app.get("/v1/tasks")
async def tasks():
    return {"tasks": TASKS, "extract_prefix": EXTRACT_PREFIX, "max_pdf_pages": MAX_PDF_PAGES}


@app.post("/v1/ocr")
async def ocr(
    file: UploadFile = File(..., description="Image (PNG/JPG/WEBP/TIFF/BMP) or PDF"),
    task: str = Form("text", description="text | table | formula | figure"),
    pages: Optional[str] = Form(None, description="PDF pages, e.g. '1-3,5' (default: all, max MAX_PDF_PAGES)"),
    dpi: int = Form(200, ge=72, le=400, description="PDF render resolution"),
):
    if task not in TASKS:
        raise HTTPException(400, f"Unknown task '{task}'. Use one of: {', '.join(TASKS)}")
    data = await _read_upload(file)
    images = _load_images(file, data, pages, dpi)

    t0 = time.perf_counter()
    results = []
    for item in images:
        t = time.perf_counter()
        out = await _ollama_ocr(TASKS[task], item["b64"])
        results.append({
            "page": item["page"],
            "image_size": item["size"],
            "text": _strip_fences(out["text"]),
            "prompt_tokens": out["prompt_tokens"],
            "output_tokens": out["output_tokens"],
            "elapsed_ms": int((time.perf_counter() - t) * 1000),
        })
    sep = "\n\n"
    return {
        "model": OCR_MODEL,
        "task": task,
        "filename": file.filename,
        "pages": results,
        "text": sep.join(r["text"] for r in results) if len(results) == 1 else
                sep.join(f"<!-- page {r['page']} -->\n{r['text']}" for r in results),
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }


@app.post("/v1/extract")
async def extract(
    file: UploadFile = File(..., description="Image or PDF (one page is used)"),
    schema: str = Form(..., description='JSON template with empty values, e.g. {"name": "", "total": ""}'),
    page: int = Form(1, ge=1, description="PDF page number"),
    dpi: int = Form(200, ge=72, le=400),
):
    try:
        template = json.loads(schema)
    except ValueError as exc:
        raise HTTPException(400, f"'schema' is not valid JSON: {exc}")
    data = await _read_upload(file)
    images = _load_images(file, data, str(page), dpi)

    t0 = time.perf_counter()
    prompt = EXTRACT_PREFIX + "\n" + json.dumps(template, ensure_ascii=False, indent=2)
    out = await _ollama_ocr(prompt, images[0]["b64"])
    parsed = _parse_json(out["text"])
    return {
        "model": OCR_MODEL,
        "filename": file.filename,
        "page": images[0]["page"],
        "data": parsed,
        "valid_json": parsed is not None,
        "raw": out["text"],
        "prompt_tokens": out["prompt_tokens"],
        "output_tokens": out["output_tokens"],
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }

import html
import io
import json
import os
from typing import Any, Optional

import fitz  # PyMuPDF
import httpx
import numpy as np
import torch
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from PIL import Image
from pydantic import BaseModel
from rapidocr_onnxruntime import RapidOCR
from transformers import CLIPModel, CLIPProcessor

app = FastAPI(
    title="Unified CPU AI Gateway",
    description=(
        "Single REST API for Summarization, Translation, STT, TTS, PDF-to-HTML "
        "(with RapidOCR fallback), RapidOCR, Zero-Shot CLIP Image Classification, "
        "and Unified Document Processing with Structured JSON Extraction."
    ),
    version="1.3.0",
)

# Service URLs from docker-compose
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
STT_BASE_URL = os.getenv("STT_BASE_URL", "http://speaches:8000")
TTS_BASE_URL = os.getenv("TTS_BASE_URL", "http://kokoro-tts:8880")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3.5:4b")
STT_MODEL = os.getenv("STT_MODEL", "Systran/faster-whisper-small")

# Initialize local CPU models once at startup
ocr_engine = RapidOCR()

CLIP_MODEL_ID = "openai/clip-vit-base-patch32"
clip_processor = CLIPProcessor.from_pretrained(CLIP_MODEL_ID)
clip_model = CLIPModel.from_pretrained(CLIP_MODEL_ID)
clip_model.eval()

DEFAULT_CLIP_LABELS = [
    "an invoice or billing statement",
    "a retail or restaurant receipt",
    "a legal contract or agreement",
    "a resume or curriculum vitae",
    "an ID card, passport, or driver license",
    "a financial report, chart, or spreadsheet",
    "a handwritten note or letter",
]

DEFAULT_EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "document_title": {"type": ["string", "null"]},
        "vendor_or_sender": {"type": ["string", "null"]},
        "recipient": {"type": ["string", "null"]},
        "document_date": {"type": ["string", "null"]},
        "reference_number": {"type": ["string", "null"]},
        "total_amount": {"type": ["number", "null"]},
        "currency": {"type": ["string", "null"]},
        "key_entities": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": [
        "document_title",
        "vendor_or_sender",
        "recipient",
        "document_date",
        "reference_number",
        "total_amount",
        "currency",
        "key_entities",
    ],
}


# ---------- Request Schemas ----------

class SummarizeRequest(BaseModel):
    text: str
    max_bullets: int = 5


class TranslateRequest(BaseModel):
    text: str
    target_language: str
    source_language: Optional[str] = "auto-detect"


class TTSRequest(BaseModel):
    text: str
    voice: str = "af_heart"
    speed: float = 1.0
    response_format: str = "mp3"


class ExtractEntitiesRequest(BaseModel):
    text: str
    json_schema: Optional[dict[str, Any]] = None
    doc_type: Optional[str] = None


# ---------- Shared Internal Helpers ----------

def _render_pdf_page_rgb(page: fitz.Page, dpi: int = 200) -> np.ndarray:
    """Renders a PyMuPDF page to an RGB NumPy array."""
    zoom = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csRGB, alpha=False)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)


def _run_rapid_ocr(img_array: np.ndarray) -> tuple[str, list[dict], float]:
    """Runs RapidOCR on an RGB NumPy array and returns (joined_text, blocks, elapsed_sec)."""
    result, elapse = ocr_engine(img_array)
    blocks = []
    lines = []
    if result:
        for box, text, confidence in result:
            blocks.append({
                "text": text,
                "confidence": round(float(confidence), 4),
                "bbox": box,
            })
            lines.append(text)
    elapsed_sec = round(sum(elapse), 4) if isinstance(elapse, list) else float(elapse or 0.0)
    return "\n".join(lines), blocks, elapsed_sec


def _ocr_page_to_html(page: fitz.Page, dpi: int = 200) -> str:
    """Converts a scanned PDF page to positioned HTML using RapidOCR bounding boxes."""
    zoom = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csRGB, alpha=False)
    img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)

    result, _ = ocr_engine(img_array)
    if not result:
        return '<div class="ocr-page empty"><p><em>[No text detected on scanned page]</em></p></div>'

    inv_zoom = 1.0 / zoom
    width_pt = round(pix.width * inv_zoom, 1)
    height_pt = round(pix.height * inv_zoom, 1)

    lines_html = []
    for box, text, conf in result:
        x0 = round(box[0][0] * inv_zoom, 1)
        y0 = round(box[0][1] * inv_zoom, 1)
        box_h = max(round((box[3][1] - box[0][1]) * inv_zoom, 1), 8.0)
        escaped_text = html.escape(text)
        lines_html.append(
            f'<p style="position:absolute;left:{x0}pt;top:{y0}pt;font-size:{box_h}pt;margin:0;" '
            f'data-ocr-conf="{round(float(conf), 3)}">{escaped_text}</p>'
        )

    return (
        f'<div class="ocr-page" style="position:relative;width:{width_pt}pt;height:{height_pt}pt;">'
        + "\n".join(lines_html)
        + "</div>"
    )


def _run_clip_classification(
    pil_img: Image.Image,
    labels: Optional[str] = None,
    hypothesis_template: str = "a document image of {}",
) -> list[dict]:
    """Classifies a PIL image against candidate text labels using CLIP."""
    candidate_labels = (
        [lbl.strip() for lbl in labels.split(",") if lbl.strip()]
        if labels
        else DEFAULT_CLIP_LABELS
    )
    if len(candidate_labels) < 2:
        raise HTTPException(
            status_code=400,
            detail="Provide at least 2 comma-separated labels for zero-shot classification.",
        )

    prompts = [hypothesis_template.format(lbl) for lbl in candidate_labels]
    inputs = clip_processor(text=prompts, images=pil_img, return_tensors="pt", padding=True)

    with torch.no_grad():
        outputs = clip_model(**inputs)
        probs = outputs.logits_per_image[0].softmax(dim=-1)

    ranked = sorted(
        zip(candidate_labels, probs.tolist()),
        key=lambda item: item[1],
        reverse=True,
    )
    return [
        {"label": label, "confidence": round(score, 4)}
        for label, score in ranked
    ]


async def _run_ollama_summary(text: str, max_bullets: int = 5, doc_type: Optional[str] = None) -> str:
    """Summarizes text using Ollama on CPU."""
    context_hint = f" (classified visually as '{doc_type}')" if doc_type else ""
    prompt = (
        f"Summarize the following document{context_hint} into at most {max_bullets} concise, "
        f"factual bullet points highlighting key entities, dates, amounts, or takeaways. "
        f"Output only the bullet points without introductory text.\n\nDocument Text:\n{text}"
    )
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={"model": LLM_MODEL, "prompt": prompt, "stream": False},
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Ollama error: {resp.text}")
        return resp.json().get("response", "").strip()

async def _ollama_generate(payload: dict[str, Any], timeout: float = 300.0) -> dict[str, Any]:
    """Calls Ollama /api/generate tuned for fast CPU execution."""
    payload.setdefault("stream", False)

    # Merge fast CPU defaults while preserving caller-specific options (e.g. temperature=0)
    default_options = {
        "num_ctx": 2048,
        "num_predict": 200,
        "num_thread": 6,
        "temperature": 0.2,
    }
    merged_options = {**default_options, **payload.get("options", {})}
    payload["options"] = merged_options

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload)
            if resp.status_code != 200:
                raise HTTPException(status_code=502, detail=f"Ollama error ({resp.status_code}): {resp.text}")
            return resp.json()
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail=f"Ollama timed out after {timeout}s on CPU.",
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach Ollama service: {exc}")
    """Calls Ollama /api/generate with thinking disabled for fast CPU responses."""
    payload.setdefault("think", False)
    payload.setdefault("stream", False)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload)
            if resp.status_code != 200:
                raise HTTPException(status_code=502, detail=f"Ollama error ({resp.status_code}): {resp.text}")
            return resp.json()
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail=f"Ollama timed out after {timeout}s on CPU. Consider switching LLM_MODEL to qwen2.5:3b or llama3.2:3b.",
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach Ollama service: {exc}")


async def _run_ollama_json_extraction(
    text: str,
    schema: dict[str, Any],
    doc_type: Optional[str] = None,
) -> dict[str, Any]:
    """Extracts structured JSON fields matching `schema` using Ollama's constrained format output."""
    context_hint = f" of type '{doc_type}'" if doc_type else ""
    prompt = (
        f"Extract structured information from the following document{context_hint}. "
        f"Return a JSON object strictly matching the requested schema. "
        f"Use null for any field not explicitly present in the text; never guess or fabricate values.\n\n"
        f"Document Text:\n{text}"
    )
    payload = {
        "model": LLM_MODEL,
        "prompt": prompt,
        "format": schema,
        "stream": False,
        "options": {"temperature": 0},
    }
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload)
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Ollama JSON extraction error: {resp.text}")

        raw_output = resp.json().get("response", "{}").strip()
        try:
            return json.loads(raw_output)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Model returned invalid JSON despite schema constraint: {exc}",
            )


# ---------- 0. OpenAI-compatible pass-through ----------
# For apps that already speak the OpenAI API (loveland_legislative's captions and draft minutes), reached over
# the shared docker network as http://ai-gateway:8080. The request body is streamed unchanged to speaches /
# ollama (a meeting recording is not held in memory), and the upstream status and body are returned as they
# are (a 404 for a model that is not pulled stays a 404). Unreachable upstream: 502.

_PASSTHROUGH_HEADERS = ("content-type", "accept")


async def _passthrough(request: Request, url: str, timeout: Optional[float]) -> Response:
    headers = {k: v for k, v in request.headers.items() if k.lower() in _PASSTHROUGH_HEADERS}
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=10.0)) as client:
        try:
            resp = await client.post(url, content=request.stream(), headers=headers)
        except httpx.HTTPError as ex:
            raise HTTPException(status_code=502, detail=f"Upstream error: {ex!r}") from ex
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        media_type=resp.headers.get("content-type", "application/json"),
    )


@app.post("/v1/audio/transcriptions")
async def openai_audio_transcriptions(request: Request):
    # no read timeout: a long recording takes a long time on CPU; the caller sets its own limit
    return await _passthrough(request, f"{STT_BASE_URL}/v1/audio/transcriptions", timeout=None)


@app.post("/v1/chat/completions")
async def openai_chat_completions(request: Request):
    return await _passthrough(request, f"{OLLAMA_BASE_URL}/v1/chat/completions", timeout=1800.0)


# ---------- 1. Text Summarization ----------

@app.post("/v1/summarize")
async def summarize_text(req: SummarizeRequest):
    summary = await _run_ollama_summary(req.text, max_bullets=req.max_bullets)
    return {"summary": summary, "model": LLM_MODEL}


# ---------- 2. Translation ----------

# ---------- 2. Translation ----------

@app.post("/v1/translate")
async def translate_text(req: TranslateRequest):
    src = req.source_language or "auto-detect"
    prompt = (
        f"Translate the following text from {src} to {req.target_language}. "
        f"Preserve tone and formatting. Output ONLY the translated text.\n\n{req.text}"
    )
    data = await _ollama_generate(
        {
            "model": LLM_MODEL,
            "prompt": prompt,
            "think": False,
            "stream": False,
            "options": {"temperature": 0.1},
        },
        timeout=300.0,
    )
    return {
        "translated_text": data.get("response", "").strip(),
        "target_language": req.target_language,
    }
    prompt = (
        f"Translate the following text from {req.source_language} to {req.target_language}. "
        f"Preserve tone and formatting. Output ONLY the translated text.\n\n{req.text}"
    )
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={"model": LLM_MODEL, "prompt": prompt, "stream": False},
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Ollama error: {resp.text}")
        return {
            "translated_text": resp.json().get("response", "").strip(),
            "target_language": req.target_language,
        }


# ---------- 3. Speech-to-Text (STT) ----------

@app.post("/v1/stt")
async def speech_to_text(
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
):
    audio_bytes = await file.read()
    files = {"file": (file.filename or "audio.wav", audio_bytes, file.content_type or "audio/wav")}
    # verbose_json: same "text" plus the detected "language" (the multilingual model detects it)
    data = {"model": STT_MODEL, "response_format": "verbose_json"}
    if language:
        data["language"] = language

    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(
            f"{STT_BASE_URL}/v1/audio/transcriptions",
            files=files,
            data=data,
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Speaches STT error: {resp.text}")
        return resp.json()


# ---------- 4. Text-to-Speech (TTS) ----------

@app.post("/v1/tts")
async def text_to_speech(req: TTSRequest):
    payload = {
        "model": "kokoro",
        "input": req.text,
        "voice": req.voice,
        "speed": req.speed,
        "response_format": req.response_format,
    }
    media_type = "audio/mpeg" if req.response_format == "mp3" else f"audio/{req.response_format}"

    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(f"{TTS_BASE_URL}/v1/audio/speech", json=payload)
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Kokoro TTS error: {resp.text}")
        return Response(content=resp.content, media_type=media_type)


# ---------- 5. PDF to HTML (with Automatic RapidOCR Fallback) ----------

@app.post("/v1/pdf-to-html", response_class=HTMLResponse)
async def pdf_to_html(
    file: UploadFile = File(...),
    preserve_layout: bool = Form(True),
    force_ocr: bool = Form(False),
    min_text_chars: int = Form(25),
    ocr_dpi: int = Form(200),
):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Uploaded file must be a PDF.")

    pdf_bytes = await file.read()
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    mode = "html" if preserve_layout else "xhtml"

    pages_html = []
    ocr_pages_count = 0

    for i, page in enumerate(doc):
        native_text = page.get_text("text").strip()
        is_scanned = force_ocr or (len(native_text) < min_text_chars)

        if is_scanned:
            ocr_pages_count += 1
            page_content = _ocr_page_to_html(page, dpi=ocr_dpi)
            source_attr = "rapidocr"
        else:
            page_content = page.get_text(mode)
            source_attr = "native"

        pages_html.append(
            f'<section class="pdf-page" data-page="{i + 1}" data-source="{source_attr}">{page_content}</section>'
        )

    full_html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>{html.escape(file.filename or 'document.pdf')}</title></head><body>"
        + "\n".join(pages_html)
        + "</body></html>"
    )
    return HTMLResponse(
        content=full_html,
        headers={
            "X-Total-Pages": str(len(doc)),
            "X-OCR-Fallback-Pages": str(ocr_pages_count),
        },
    )


# ---------- 6. RapidOCR ----------

@app.post("/v1/ocr")
async def rapid_ocr(file: UploadFile = File(...)):
    image_bytes = await file.read()
    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid image file.")

    text, blocks, elapsed_sec = _run_rapid_ocr(np.array(pil_img))
    return {
        "text": text,
        "blocks": blocks,
        "inference_seconds": elapsed_sec,
    }


# ---------- 7. Zero-Shot Image Classification (CLIP) ----------

@app.post("/v1/classify-image")
async def classify_image(
    file: UploadFile = File(...),
    labels: Optional[str] = Form(
        None,
        description="Comma-separated candidate labels. Uses defaults if omitted.",
    ),
    hypothesis_template: str = Form("a photo of {}"),
):
    image_bytes = await file.read()
    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid image file.")

    predictions = _run_clip_classification(pil_img, labels, hypothesis_template)
    return {
        "model": CLIP_MODEL_ID,
        "predictions": predictions,
    }


# ---------- 8. Standalone Structured JSON Entity Extraction ----------

@app.post("/v1/extract-entities")
async def extract_entities(req: ExtractEntitiesRequest):
    schema = req.json_schema or DEFAULT_EXTRACTION_SCHEMA
    entities = await _run_ollama_json_extraction(req.text, schema=schema, doc_type=req.doc_type)
    return {
        "model": LLM_MODEL,
        "entities": entities,
    }


# ---------- 9. Unified Document Processing Pipeline ----------

@app.post("/v1/process-document")
async def process_document(
    file: UploadFile = File(...),
    labels: Optional[str] = Form(
        None,
        description="Optional comma-separated document types for CLIP classification.",
    ),
    json_schema: Optional[str] = Form(
        None,
        description="Optional JSON Schema string defining structured fields to extract.",
    ),
    extract_entities: bool = Form(True),
    include_summary: bool = Form(True),
    max_bullets: int = Form(5),
    force_ocr: bool = Form(False),
    min_text_chars: int = Form(25),
    ocr_dpi: int = Form(200),
    max_context_chars: int = Form(12000),
):
    """
    End-to-end CPU document pipeline:
    1. Accepts PDF or image file.
    2. Extracts text via native PyMuPDF and/or RapidOCR fallback.
    3. Classifies document type visually using CLIP.
    4. Extracts structured JSON fields using Ollama's JSON schema format output.
    5. Summarizes extracted text using Ollama.
    """
    active_schema = DEFAULT_EXTRACTION_SCHEMA
    if json_schema:
        try:
            parsed_schema = json.loads(json_schema)
            if not isinstance(parsed_schema, dict):
                raise ValueError("Schema must be a JSON object.")
            active_schema = parsed_schema
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid json_schema parameter: {exc}")

    file_bytes = await file.read()
    filename = file.filename or "upload"
    content_type = (file.content_type or "").lower()
    is_pdf = filename.lower().endswith(".pdf") or content_type == "application/pdf"

    page_extractions = []
    full_text_parts = []
    preview_pil_img: Optional[Image.Image] = None

    if is_pdf:
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid or corrupted PDF file.")

        if len(doc) == 0:
            raise HTTPException(status_code=400, detail="Uploaded PDF has 0 pages.")

        for i, page in enumerate(doc):
            native_text = page.get_text("text").strip()
            use_ocr = force_ocr or (len(native_text) < min_text_chars)

            page_rgb = _render_pdf_page_rgb(page, dpi=ocr_dpi) if (i == 0 or use_ocr) else None
            if i == 0 and page_rgb is not None:
                preview_pil_img = Image.fromarray(page_rgb)

            if use_ocr and page_rgb is not None:
                extracted_text, _, _ = _run_rapid_ocr(page_rgb)
                method = "rapidocr"
            else:
                extracted_text = native_text
                method = "native_pdf"

            page_extractions.append({
                "page": i + 1,
                "extraction_method": method,
                "char_count": len(extracted_text),
            })
            if extracted_text:
                full_text_parts.append(f"--- Page {i + 1} ---\n{extracted_text}")
    else:
        try:
            preview_pil_img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file format. Upload a valid PDF or image (PNG/JPG/WEBP).",
            )

        extracted_text, _, _ = _run_rapid_ocr(np.array(preview_pil_img))
        page_extractions.append({
            "page": 1,
            "extraction_method": "rapidocr",
            "char_count": len(extracted_text),
        })
        if extracted_text:
            full_text_parts.append(extracted_text)

    # Step 2: Classify document type visually with CLIP
    classifications = _run_clip_classification(
        preview_pil_img,
        labels=labels,
        hypothesis_template="a document image of {}",
    )
    top_doc_type = classifications[0]["label"]

    # Prepare text for Ollama steps
    combined_text = "\n\n".join(full_text_parts).strip()
    truncated = len(combined_text) > max_context_chars
    text_for_llm = combined_text[:max_context_chars]

    # Step 3: Structured JSON Entity Extraction via Ollama Schema Format
    extracted_entities: Optional[dict[str, Any]] = None
    if extract_entities:
        if text_for_llm:
            extracted_entities = await _run_ollama_json_extraction(
                text_for_llm,
                schema=active_schema,
                doc_type=top_doc_type,
            )
        else:
            extracted_entities = {}

    # Step 4: Bullet-Point Summary via Ollama
    summary: Optional[str] = None
    if include_summary:
        if text_for_llm:
            summary = await _run_ollama_summary(
                text_for_llm,
                max_bullets=max_bullets,
                doc_type=top_doc_type,
            )
        else:
            summary = "No readable text could be extracted from the document."

    return {
        "filename": filename,
        "file_type": "pdf" if is_pdf else "image",
        "classification": {
            "top_label": top_doc_type,
            "confidence": classifications[0]["confidence"],
            "all_scores": classifications,
        },
        "extraction": {
            "total_pages": len(page_extractions),
            "pages": page_extractions,
            "truncated_for_llm": truncated,
            "text": combined_text,
        },
        "structured_entities": extracted_entities,
        "summary": {
            "model": LLM_MODEL,
            "bullets": summary,
        } if include_summary else None,
    }


@app.get("/health")
async def health():
    return {"status": "ok"}

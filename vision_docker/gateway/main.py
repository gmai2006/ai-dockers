"""Vision Gateway: a local vision language model (Ollama) behind a small FastAPI service.

Endpoints
  GET  /health              gateway up, Ollama reachable, model pulled
  POST /v1/describe-image   multipart file (+ optional prompt) -> plain-text description
  POST /v1/suggest-type     multipart file + types (JSON list) -> ranked request types (schema-constrained)
  POST /api/chat            Ollama pass-through (the 311 app's PhotoSuggestionService calls this)
  GET  /api/tags            Ollama pass-through (installed models)

The photo is processed in memory and never stored.
"""

import base64
import json
import os
import time
from typing import Optional

import httpx
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434").rstrip("/")
VISION_MODEL = os.getenv("VISION_MODEL", "qwen2.5vl:3b")
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "300"))
MAX_IMAGE_MB = int(os.getenv("MAX_IMAGE_MB", "8"))

app = FastAPI(
    title="Vision Gateway",
    version="1.0.0",
    description="Local vision language model (Ollama) for photo description and request-type suggestion.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


async def _read_image(file: UploadFile) -> bytes:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_IMAGE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Image larger than {MAX_IMAGE_MB} MB")
    return data


async def _chat(body: dict) -> dict:
    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            r = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=body)
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail=f"Ollama timed out after {OLLAMA_TIMEOUT}s")
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Ollama unreachable: {e}")
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Ollama answered {r.status_code}: {r.text[:300]}")
    return r.json()


@app.get("/health")
async def health():
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            r.raise_for_status()
            names = [m.get("name", "") for m in r.json().get("models", [])]
    except httpx.HTTPError as e:
        raise HTTPException(status_code=503, detail=f"Ollama unreachable: {e}")
    pulled = any(n == VISION_MODEL or n == f"{VISION_MODEL}:latest" for n in names)
    return {
        "status": "ok" if pulled else "pulling",
        "model": VISION_MODEL,
        "model_ready": pulled,
        "ollama_models": names,
    }


@app.post("/v1/describe-image")
async def describe_image(
    file: UploadFile = File(...),
    prompt: str = Form("Describe this photo in two or three sentences. Mention any damage or hazard."),
    model: Optional[str] = Form(None),
):
    image = await _read_image(file)
    t0 = time.perf_counter()
    out = await _chat(
        {
            "model": model or VISION_MODEL,
            "stream": False,
            "options": {"temperature": 0},
            "messages": [
                {"role": "user", "content": prompt, "images": [base64.b64encode(image).decode()]}
            ],
        }
    )
    return {
        "description": out.get("message", {}).get("content", "").strip(),
        "model": model or VISION_MODEL,
        "latency_ms": round((time.perf_counter() - t0) * 1000),
    }


@app.post("/v1/suggest-type")
async def suggest_type(
    file: UploadFile = File(...),
    types: str = Form(..., description='JSON list: [{"code": "POTHOLE", "name": "Pothole", "description": "..."}]'),
    max_suggestions: int = Form(3),
    model: Optional[str] = Form(None),
):
    """Ranks the given request types for the photo (the same prompt and schema as the 311 app)."""
    try:
        type_list = json.loads(types)
        codes = [str(t["code"]) for t in type_list]
    except (ValueError, KeyError, TypeError):
        raise HTTPException(status_code=400, detail="types must be a JSON list of objects with a 'code'")
    if len(codes) < 1:
        raise HTTPException(status_code=400, detail="types is empty")
    image = await _read_image(file)

    listing = ""
    for t in type_list:
        line = f"- {t['code']}: {t.get('name', t['code'])}"
        if t.get("description"):
            line += f" — {t['description']}"
        listing += line + "\n"
    schema = {
        "type": "object",
        "properties": {
            "suggestions": {
                "type": "array",
                "maxItems": max_suggestions,
                "items": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string", "enum": codes},
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    },
                    "required": ["code", "confidence"],
                },
            }
        },
        "required": ["suggestions"],
    }
    t0 = time.perf_counter()
    out = await _chat(
        {
            "model": model or VISION_MODEL,
            "stream": False,
            "format": schema,
            "options": {"temperature": 0},
            "messages": [
                {
                    "role": "system",
                    "content": "You help residents of a city report problems with a photo. Rank which of the"
                    f" listed request types the photo most likely shows, best first, at most {max_suggestions},"
                    " each with a confidence from 0 to 1. Use only the codes in the list. If nothing fits,"
                    " give low confidence. Request types:\n" + listing,
                },
                {
                    "role": "user",
                    "content": "Which request types does this photo show?",
                    "images": [base64.b64encode(image).decode()],
                },
            ],
        }
    )
    try:
        answer = json.loads(out.get("message", {}).get("content", ""))
    except ValueError:
        raise HTTPException(status_code=502, detail="The model did not answer JSON")
    seen, suggestions = set(), []
    for s in answer.get("suggestions", []):
        code = s.get("code")
        if code in codes and code not in seen:
            seen.add(code)
            c = max(0.0, min(1.0, float(s.get("confidence", 0))))
            suggestions.append({"code": code, "confidence": round(c, 2)})
    suggestions.sort(key=lambda s: s["confidence"], reverse=True)
    return {
        "suggestions": suggestions[:max_suggestions],
        "model": model or VISION_MODEL,
        "latency_ms": round((time.perf_counter() - t0) * 1000),
    }


async def _passthrough(request: Request, path: str) -> Response:
    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            r = await client.request(
                request.method,
                f"{OLLAMA_BASE_URL}{path}",
                content=await request.body(),
                headers={"Content-Type": request.headers.get("content-type", "application/json")},
            )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail=f"Ollama timed out after {OLLAMA_TIMEOUT}s")
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Ollama unreachable: {e}")
    return Response(content=r.content, status_code=r.status_code,
                    media_type=r.headers.get("content-type", "application/json"))


@app.post("/api/chat")
async def ollama_chat(request: Request):
    return await _passthrough(request, "/api/chat")


@app.get("/api/tags")
async def ollama_tags(request: Request):
    return await _passthrough(request, "/api/tags")

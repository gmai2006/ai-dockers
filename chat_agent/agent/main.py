"""Chat agent: one REST API in front of Ollama (LLM), Speaches/faster-whisper (STT) and Kokoro (TTS).

Endpoints
  POST   /v1/chat            text in, text out (JSON, or SSE when "stream": true)
  POST   /v1/chat/voice      audio in, transcript + reply + spoken reply (base64 mp3) out
  POST   /v1/tts             text to speech (audio bytes)
  POST   /v1/stt             speech to text
  DELETE /v1/sessions/{id}   forget a conversation
  POST   /v1/chat/completions  OpenAI-compatible pass-through to Ollama (for Haystack/Hayhooks, SDKs)
  GET    /health
Sessions live in memory (lost on restart). Replace _sessions with Redis/Postgres for several replicas.
"""
import base64
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Optional

import httpx
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
STT_BASE_URL = os.getenv("STT_BASE_URL", "http://speaches:8000")
TTS_BASE_URL = os.getenv("TTS_BASE_URL", "http://kokoro-tts:8880")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:4b")
STT_MODEL = os.getenv("STT_MODEL", "Systran/faster-whisper-small")
TTS_VOICE = {"es": os.getenv("TTS_VOICE_ES", "ef_dora"), "en": os.getenv("TTS_VOICE_EN", "af_heart")}
API_KEY = os.getenv("API_KEY", "")
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "8"))
SESSION_TTL_S = 3600
SYSTEM_PROMPT = Path(os.getenv("SYSTEM_PROMPT_FILE", "/app/prompts/system.md")).read_text(encoding="utf-8")

app = FastAPI(title="Loveland Chat Agent", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


def check_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


# ---------- sessions ----------
_sessions: dict[str, dict] = {}


def _session(session_id: Optional[str]) -> tuple[str, list[dict]]:
    now = time.time()
    for sid in [s for s, v in _sessions.items() if now - v["ts"] > SESSION_TTL_S]:
        del _sessions[sid]
    sid = session_id or str(uuid.uuid4())
    s = _sessions.setdefault(sid, {"messages": [], "ts": now})
    s["ts"] = now
    return sid, s["messages"]


def _trim(messages: list[dict]) -> None:
    del messages[: max(0, len(messages) - 2 * MAX_HISTORY_TURNS)]


# ---------- language ----------
_ES_WORDS = {"el", "la", "los", "las", "de", "que", "y", "en", "un", "una", "es", "por", "para", "con", "no",
             "hola", "gracias", "puedo", "cómo", "como", "dónde", "donde", "qué", "quiero", "necesito", "mi",
             "su", "se", "del", "al", "está", "esta", "hay", "favor", "ayuda", "basura", "calle"}


def detect_lang(text: str) -> str:
    words = re.findall(r"[a-záéíóúñü]+", text.lower())
    if not words:
        return "en"
    hits = sum(w in _ES_WORDS for w in words) + 2 * bool(re.search(r"[¿¡ñáéíóú]", text.lower()))
    return "es" if hits / len(words) >= 0.2 or hits >= 3 else "en"


# ---------- LLM ----------
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: Optional[str] = None
    context: Optional[str] = Field(default=None, max_length=8000,
                                   description="Facts for this turn (e.g. retrieved city documents, the resident's open requests)")
    stream: bool = False


def _payload(history: list[dict], context: Optional[str], stream: bool) -> dict:
    system = SYSTEM_PROMPT + (f"\n\nFacts you may use:\n{context}" if context else "")
    return {
        "model": LLM_MODEL,
        "messages": [{"role": "system", "content": system}, *history],
        "stream": stream,
        "think": False,  # Qwen3 reasoning off: faster, and nothing to read aloud
        "options": {"temperature": 0.3, "num_ctx": 4096},
    }


async def _chat(history: list[dict], context: Optional[str]) -> str:
    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            r = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=_payload(history, context, False))
        except httpx.HTTPError as ex:
            raise HTTPException(status_code=502, detail=f"LLM unreachable: {ex!r}") from ex
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"LLM error: {r.text}")
    return re.sub(r"<think>.*?</think>", "", r.json()["message"]["content"], flags=re.S).strip()


@app.post("/v1/chat", dependencies=[Depends(check_key)])
async def chat(req: ChatRequest):
    sid, history = _session(req.session_id)
    history.append({"role": "user", "content": req.message})
    _trim(history)

    if not req.stream:
        reply = await _chat(history, req.context)
        history.append({"role": "assistant", "content": reply})
        return {"session_id": sid, "reply": reply, "lang": detect_lang(reply), "model": LLM_MODEL}

    async def events():
        parts: list[str] = []
        yield f"data: {json.dumps({'session_id': sid})}\n\n"
        async with httpx.AsyncClient(timeout=300.0) as client:
            try:
                async with client.stream("POST", f"{OLLAMA_BASE_URL}/api/chat",
                                         json=_payload(history, req.context, True)) as r:
                    async for line in r.aiter_lines():
                        if not line:
                            continue
                        chunk = json.loads(line).get("message", {}).get("content", "")
                        if chunk:
                            parts.append(chunk)
                            yield f"data: {json.dumps({'delta': chunk})}\n\n"
            except httpx.HTTPError as ex:
                yield f"data: {json.dumps({'error': repr(ex)})}\n\n"
        history.append({"role": "assistant", "content": "".join(parts).strip()})
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


# ---------- STT / TTS ----------
async def _stt(audio: UploadFile, language: Optional[str]) -> str:
    data = {"model": STT_MODEL, "response_format": "json"}
    if language:
        data["language"] = language  # omit to let Whisper auto-detect es/en
    files = {"file": (audio.filename or "audio.webm", await audio.read(), audio.content_type or "audio/webm")}
    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            r = await client.post(f"{STT_BASE_URL}/v1/audio/transcriptions", data=data, files=files)
        except httpx.HTTPError as ex:
            raise HTTPException(status_code=502, detail=f"STT unreachable: {ex!r}") from ex
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"STT error: {r.text}")
    return r.json().get("text", "").strip()


async def _tts(text: str, lang: str) -> bytes:
    body = {"model": "kokoro", "input": text, "voice": TTS_VOICE.get(lang, TTS_VOICE["en"]),
            "response_format": "mp3"}
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            r = await client.post(f"{TTS_BASE_URL}/v1/audio/speech", json=body)
        except httpx.HTTPError as ex:
            raise HTTPException(status_code=502, detail=f"TTS unreachable: {ex!r}") from ex
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"TTS error: {r.text}")
    return r.content


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    lang: Optional[str] = None


@app.post("/v1/tts", dependencies=[Depends(check_key)])
async def tts(req: TTSRequest):
    return Response(content=await _tts(req.text, req.lang or detect_lang(req.text)), media_type="audio/mpeg")


@app.post("/v1/stt", dependencies=[Depends(check_key)])
async def stt(file: UploadFile = File(...), language: Optional[str] = Form(default=None)):
    return {"text": await _stt(file, language)}


@app.post("/v1/chat/voice", dependencies=[Depends(check_key)])
async def chat_voice(
    file: UploadFile = File(...),
    session_id: Optional[str] = Form(default=None),
    language: Optional[str] = Form(default=None),
    context: Optional[str] = Form(default=None),
):
    transcript = await _stt(file, language)
    if not transcript:
        raise HTTPException(status_code=422, detail="No speech detected")
    sid, history = _session(session_id)
    history.append({"role": "user", "content": transcript})
    _trim(history)
    reply = await _chat(history, context)
    history.append({"role": "assistant", "content": reply})
    lang = detect_lang(reply)
    audio = await _tts(reply, lang)
    return {"session_id": sid, "transcript": transcript, "reply": reply, "lang": lang,
            "audio_base64": base64.b64encode(audio).decode(), "audio_mime": "audio/mpeg"}


@app.delete("/v1/sessions/{session_id}", dependencies=[Depends(check_key)])
async def delete_session(session_id: str):
    _sessions.pop(session_id, None)
    return {"deleted": session_id}


@app.post("/v1/chat/completions", dependencies=[Depends(check_key)])
async def openai_chat_completions(request: Request):
    """OpenAI-compatible pass-through: lets resident's Hayhooks agent (OpenAI client) use the local model.
    Set OPENAI_BASE_URL=http://chat-agent:8080/v1 there. Body and status are relayed unchanged."""
    headers = {k: v for k, v in request.headers.items() if k.lower() in ("content-type", "accept")}
    async with httpx.AsyncClient(timeout=httpx.Timeout(1800.0, connect=10.0)) as client:
        try:
            r = await client.post(f"{OLLAMA_BASE_URL}/v1/chat/completions", content=await request.body(), headers=headers)
        except httpx.HTTPError as ex:
            raise HTTPException(status_code=502, detail=f"Upstream error: {ex!r}") from ex
    return Response(content=r.content, status_code=r.status_code,
                    media_type=r.headers.get("content-type", "application/json"))


@app.get("/health")
async def health():
    out = {"status": "ok", "model": LLM_MODEL, "sessions": len(_sessions)}
    async with httpx.AsyncClient(timeout=5.0) as client:
        for name, url in (("llm", f"{OLLAMA_BASE_URL}/api/tags"), ("stt", f"{STT_BASE_URL}/health"),
                          ("tts", f"{TTS_BASE_URL}/health")):
            try:
                out[name] = "up" if (await client.get(url)).status_code < 500 else "down"
            except httpx.HTTPError:
                out[name] = "down"
    return out

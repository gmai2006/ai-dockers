"""FastAPI wrapper around PaddleOCR 3.x (PP-OCR pipeline)."""
import io
import os
import threading
from typing import Any

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from paddleocr import PaddleOCR

DEFAULT_LANG = os.getenv("OCR_LANG", "en")
DEVICE = os.getenv("OCR_DEVICE", "cpu")  # "cpu" or "gpu:0"
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))

app = FastAPI(title="PaddleOCR API", version="1.0.0")

_engines: dict[str, PaddleOCR] = {}
_lock = threading.Lock()


def get_engine(lang: str) -> PaddleOCR:
    """Create (once) and cache a PaddleOCR pipeline per language."""
    with _lock:
        if lang not in _engines:
            _engines[lang] = PaddleOCR(
                lang=lang,
                device=DEVICE,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=True,
            )
        return _engines[lang]


@app.on_event("startup")
def warm_up() -> None:
    print(f"Loading PaddleOCR (lang={DEFAULT_LANG}, device={DEVICE})...", flush=True)
    get_engine(DEFAULT_LANG)
    print("PaddleOCR ready.", flush=True)


def _to_list(x: Any) -> Any:
    return x.tolist() if hasattr(x, "tolist") else x


@app.post("/ocr")
async def run_ocr(
    file: UploadFile = File(...),
    lang: str = Form(DEFAULT_LANG),
    min_score: float = Form(0.0),
):
    data = await file.read()
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File larger than {MAX_UPLOAD_MB} MB")
    try:
        image = Image.open(io.BytesIO(data)).convert("RGB")
    except UnidentifiedImageError:
        raise HTTPException(400, "Unsupported or corrupt image file")

    # PaddleOCR expects BGR numpy arrays
    img = np.array(image)[:, :, ::-1].copy()

    engine = get_engine(lang)
    with _lock:  # Paddle predictors are not thread-safe
        results = engine.predict(img)

    lines = []
    for res in results:
        r = res.json.get("res", res.json) if hasattr(res, "json") else res
        texts = r.get("rec_texts", [])
        scores = r.get("rec_scores", [])
        boxes = r.get("rec_polys", r.get("dt_polys", []))
        for text, score, box in zip(texts, scores, boxes):
            if float(score) >= min_score:
                lines.append({"text": text, "score": round(float(score), 4), "box": _to_list(box)})

    return {
        "filename": file.filename,
        "lang": lang,
        "text": "\n".join(line["text"] for line in lines),
        "lines": lines,
    }


@app.get("/health")
def health_check():
    return {"status": "ok", "device": DEVICE, "loaded_langs": list(_engines)}

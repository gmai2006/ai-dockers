import io
import time
from contextlib import asynccontextmanager
from typing import Literal, Optional

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from app.config import settings
from app.detector import EgoBlurOnnxEngine

engine: Optional[EgoBlurOnnxEngine] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global engine
    engine = EgoBlurOnnxEngine()
    yield
    engine = None


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Pure ONNX Runtime service for blurring faces and license plates.",
    lifespan=lifespan,
)


@app.get("/health")
def health_check():
    if engine is None:
        raise HTTPException(status_code=503, detail="Inference engine not initialized")
    return {
        "status": "healthy",
        "loaded_models": list(engine.sessions.keys()),
    }


@app.post("/api/v1/anonymize")
async def anonymize_image(
    file: UploadFile = File(..., description="Image file (JPEG, PNG, WEBP)"),
    blur_faces: bool = Query(True, description="Enable face blurring"),
    blur_plates: bool = Query(True, description="Enable license plate blurring"),
    face_threshold: float = Query(settings.default_face_threshold, ge=0.0, le=1.0),
    lp_threshold: float = Query(settings.default_lp_threshold, ge=0.0, le=1.0),
    output_format: Literal["jpeg", "png"] = Query("jpeg", description="Output image encoding"),
    jpeg_quality: int = Query(92, ge=50, le=100, description="JPEG compression quality"),
):
    if engine is None:
        raise HTTPException(status_code=503, detail="Inference engine unavailable")

    contents = await file.read()
    max_bytes = settings.max_image_size_mb * 1024 * 1024
    if len(contents) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds maximum allowed size of {settings.max_image_size_mb} MB",
        )

    np_buffer = np.frombuffer(contents, np.uint8)
    image_bgr = cv2.imdecode(np_buffer, cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise HTTPException(status_code=400, detail="Invalid or corrupted image file")

    start_time = time.perf_counter()
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)

    boxes, face_count, plate_count = engine.detect(
        image_rgb=image_rgb,
        face_threshold=face_threshold,
        lp_threshold=lp_threshold,
        blur_faces=blur_faces,
        blur_plates=blur_plates,
    )
    anonymized_bgr = engine.apply_elliptical_blur(image_bgr, boxes)

    if output_format == "png":
        success, encoded = cv2.imencode(".png", anonymized_bgr)
        media_type = "image/png"
    else:
        success, encoded = cv2.imencode(
            ".jpg", anonymized_bgr, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality]
        )
        media_type = "image/jpeg"

    if not success:
        raise HTTPException(status_code=500, detail="Failed to encode anonymized image")

    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

    return StreamingResponse(
        io.BytesIO(encoded.tobytes()),
        media_type=media_type,
        headers={
            "X-Faces-Blurred": str(face_count),
            "X-Plates-Blurred": str(plate_count),
            "X-Processing-Time-Ms": str(elapsed_ms),
        },
    )

"""FastAPI inference service for the skin-lesion classifier.

Design goals:
- Load the model ONCE at startup (lifespan), never per request.
- Validate uploads by *content* (decode the image), not just MIME.
- Reuse the exact training preprocessing via ml.predict.
- Return seven class scores, calibrated confidence, urgency, optional Grad-CAM.

This is an INTERNAL service. Bind it to 127.0.0.1 behind the Express API; never
expose it directly to the public internet in production.

Run:  uvicorn app.service:app --host 127.0.0.1 --port 8000
Env:  SKIN_MODEL_CHECKPOINT (default ml/models/efficientnet_b0.pt)
      SKIN_DEVICE (default cpu)
"""
from __future__ import annotations

import io
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError

# ---- import the shared ML package (repo root on sys.path when run via uvicorn) ----
from ml.config import CLASSES, IMG_SIZE, MALIGNANT
from ml.predict import Predictor

MAX_BYTES = 10 * 1024 * 1024  # 10 MB hard cap (Express also enforces this)
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "BMP"}

_state: dict = {}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ckpt = os.environ.get("SKIN_MODEL_CHECKPOINT", "ml/models/efficientnet_b0.pt")
    device = os.environ.get("SKIN_DEVICE", "cpu")
    _state["predictor"] = Predictor(checkpoint=ckpt, device=device)
    yield
    _state.clear()


app = FastAPI(title="Skin Lesion Inference Service", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    p: Predictor | None = _state.get("predictor")
    if p is None:
        return JSONResponse(status_code=503, content={"status": "loading"})
    return {
        "status": "ok",
        "model_version": p.model_version,
        "arch": p.arch,
        "classes": p.classes,
        "temperature": p.temperature,
    }


@app.get("/model/info")
def model_info():
    p: Predictor | None = _state.get("predictor")
    if p is None:
        raise HTTPException(status_code=503, detail="model not loaded")
    return {
        "model_version": p.model_version,
        "arch": p.arch,
        "classes": p.classes,
        "class_names": {c: c for c in p.classes},
        "img_size": IMG_SIZE,
        "malignant_classes": sorted(MALIGNANT),
        "temperature": p.temperature,
        "device": p.device,
    }


def _read_image(upload: UploadFile) -> Image.Image:
    data = upload.file.read(MAX_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="empty upload")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="image exceeds 10 MB limit")
    try:
        img = Image.open(io.BytesIO(data))
        fmt = (img.format or "").upper()
        if fmt not in ALLOWED_FORMATS:
            raise HTTPException(status_code=415,
                                detail=f"unsupported image format: {fmt or 'unknown'}")
        img = img.convert("RGB")
        img.load()
        return img
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=400, detail="file is not a valid image")


@app.post("/predict")
def predict(
    file: UploadFile = File(...),
    explain: bool = Form(True),
):
    p: Predictor | None = _state.get("predictor")
    if p is None:
        raise HTTPException(status_code=503, detail="model not loaded")
    img = _read_image(file)
    try:
        result = p.predict(img, explain=explain)
    except RuntimeError as exc:  # e.g. unexpected tensor shape
        raise HTTPException(status_code=500, detail=f"inference failed: {exc}")
    return result


@app.post("/gradcam")
def gradcam(file: UploadFile = File(...)):
    """Re-run inference and return only the Grad-CAM overlay (data URI)."""
    p: Predictor | None = _state.get("predictor")
    if p is None:
        raise HTTPException(status_code=503, detail="model not loaded")
    img = _read_image(file)
    result = p.predict(img, explain=True)
    return {"gradcam": result["gradcam"], "top_class": result["top_class"]}

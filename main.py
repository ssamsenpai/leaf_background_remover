"""
main.py — FastAPI application for the Leaf Background Remover.

Endpoints:
  GET  /                   → serve index.html
  POST /process            → remove background, return base64 JSON
  GET  /download/{filename}→ download processed PNG
  GET  /health             → health check
"""

import io
import time
import uuid
from typing import Dict

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from processor import get_image_base64, process_image

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title="Leaf Background Remover", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store: filename → PNG bytes
_processed_store: Dict[str, bytes] = {}

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
async def serve_ui():
    return FileResponse("static/index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/process")
async def process(file: UploadFile = File(...)):
    # --- validate extension (skip for clipboard pastes which have no filename) ---
    if file.filename:
        from pathlib import Path
        suffix = Path(file.filename).suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file format '{suffix}'. Accepted: JPG, JPEG, PNG.",
            )

    # --- read & validate size ---
    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File too large. Maximum allowed size is 10 MB.",
        )

    # --- open original for metadata ---
    try:
        original_img = Image.open(io.BytesIO(raw_bytes))
        original_size = list(original_img.size)  # [w, h]
        original_b64 = get_image_base64(original_img)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Cannot read image: {exc}")

    # --- process ---
    try:
        t0 = time.perf_counter()
        processed_img = process_image(raw_bytes)
        elapsed_ms = round((time.perf_counter() - t0) * 1000)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Processing failed: {exc}")

    # --- encode result ---
    processed_b64 = get_image_base64(processed_img)

    # --- store PNG bytes for download ---
    buf = io.BytesIO()
    processed_img.save(buf, format="PNG")
    png_bytes = buf.getvalue()
    filename = f"{uuid.uuid4().hex}.png"
    _processed_store[filename] = png_bytes

    return JSONResponse(
        content={
            "original_b64": original_b64,
            "processed_b64": processed_b64,
            "original_size": original_size,
            "processed_size": [384, 384],
            "processing_time_ms": elapsed_ms,
            "download_filename": filename,
        }
    )


@app.get("/download/{filename}")
async def download(filename: str):
    # Basic safety: reject any path traversal attempts
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    png_bytes = _processed_store.get(filename)
    if png_bytes is None:
        raise HTTPException(status_code=404, detail="File not found or session expired.")

    return StreamingResponse(
        io.BytesIO(png_bytes),
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

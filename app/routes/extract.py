"""POST /extract-fabric — upload garment, extract textile pattern."""

import asyncio
import logging
import time

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import get_settings
from app.services.fabric_extractor import extract_fabric
from app.utils.storage import new_session_id, public_url, save_bytes

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/extract-fabric")
async def extract_fabric_endpoint(
    file: UploadFile = File(...),
    input_type: str = Form("garment"),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(400, "File must be an image")

    data = await file.read()
    if len(data) == 0:
        raise HTTPException(400, "Empty file")

    from app.config import get_settings

    if len(data) > get_settings().max_upload_bytes:
        raise HTTPException(413, f"File exceeds {get_settings().max_upload_mb}MB limit")

    try:
        t0 = time.perf_counter()
        result_bytes, meta = await asyncio.to_thread(extract_fabric, data, input_type)
        logger.info("extract-fabric completed in %.1fs", time.perf_counter() - t0)
    except Exception as exc:
        logger.exception("Fabric extraction failed")
        raise HTTPException(500, f"Fabric extraction failed: {exc}") from exc

    session_id = new_session_id()
    filename = "extracted.png"
    save_bytes(result_bytes, session_id, filename)
    save_bytes(data, session_id, "original" + _ext(file.filename))

    settings = get_settings()
    payload: dict = {
        "session_id": session_id,
        "image_url": public_url(session_id, filename),
        "metadata": meta,
    }
    if settings.include_base64:
        payload["image_base64"] = _b64(result_bytes)
    return payload


def _ext(name: str | None) -> str:
    if name and "." in name:
        return "." + name.rsplit(".", 1)[-1].lower()
    return ".jpg"


def _b64(data: bytes) -> str:
    import base64

    return base64.b64encode(data).decode()

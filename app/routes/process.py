"""Additional image processing: watermark removal, fold correction."""

import asyncio
import base64
import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import get_settings
from app.services.watermark_removal import reduce_watermark
from app.utils.storage import new_session_id, public_url, save_bytes

router = APIRouter(prefix="/process", tags=["process"])
logger = logging.getLogger(__name__)


@router.post("/remove-watermark")
async def remove_watermark_endpoint(
    file: UploadFile | None = File(None),
    session_id: str | None = Form(None),
):
    data = await _read(file, session_id)

    try:
        result_bytes, meta = await asyncio.to_thread(reduce_watermark, data)
    except Exception as exc:
        raise HTTPException(500, f"Watermark removal failed: {exc}") from exc

    sid = session_id or new_session_id()
    fname = "watermark_removed.png"
    save_bytes(result_bytes, sid, fname)

    payload = {
        "session_id": sid,
        "image_url": public_url(sid, fname),
        "metadata": meta,
    }
    if get_settings().include_base64:
        payload["image_base64"] = base64.b64encode(result_bytes).decode()
    return payload


async def _read(file: UploadFile | None, session_id: str | None) -> bytes:
    if file is not None:
        data = await file.read()
        if data:
            return data
    if session_id:
        from app.config import get_settings

        for name in ("original.png", "extracted.png"):
            path = get_settings().storage_path / session_id / name
            if path.exists():
                return path.read_bytes()
    raise HTTPException(400, "Provide file or session_id")

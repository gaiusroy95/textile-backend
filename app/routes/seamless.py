"""POST /generate-seamless — create repeatable textile tile."""

import asyncio
import base64
import logging
import time

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.services.seamless_tile import create_seamless_tile
from app.utils.storage import new_session_id, public_url, save_bytes

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/generate-seamless")
async def generate_seamless_endpoint(
    file: UploadFile | None = File(None),
    session_id: str | None = Form(None),
    image_base64: str | None = Form(None),
):
    data = await _resolve_image(file, session_id, image_base64)

    from app.config import get_settings

    try:
        t0 = time.perf_counter()
        tile_bytes, preview_bytes, meta = await asyncio.to_thread(create_seamless_tile, data)
        logger.info("generate-seamless completed in %.1fs", time.perf_counter() - t0)
    except Exception as exc:
        logger.exception("Seamless generation failed")
        raise HTTPException(500, f"Seamless generation failed: {exc}") from exc

    sid = session_id or new_session_id()
    save_bytes(tile_bytes, sid, "seamless_tile.png")
    save_bytes(preview_bytes, sid, "seamless_preview.png")

    settings = get_settings()
    payload: dict = {
        "session_id": sid,
        "tile_url": public_url(sid, "seamless_tile.png"),
        "preview_url": public_url(sid, "seamless_preview.png"),
        "metadata": meta,
    }
    if settings.include_base64:
        payload["tile_base64"] = base64.b64encode(tile_bytes).decode()
        payload["preview_base64"] = base64.b64encode(preview_bytes).decode()
    return payload


async def _resolve_image(
    file: UploadFile | None,
    session_id: str | None,
    image_base64: str | None,
) -> bytes:
    if file is not None:
        data = await file.read()
        if data:
            return data

    if image_base64:
        return base64.b64decode(image_base64)

    if session_id:
        from pathlib import Path

        from app.config import get_settings

        for name in ("extracted.png", "seamless_tile.png"):
            path = get_settings().storage_path / session_id / name
            if path.exists():
                return path.read_bytes()

    raise HTTPException(400, "Provide file, image_base64, or valid session_id")

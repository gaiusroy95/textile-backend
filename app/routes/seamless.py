"""POST /generate-seamless — create repeatable textile tile."""

import base64

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.services.seamless_tile import create_seamless_tile
from app.utils.storage import new_session_id, public_url, save_bytes

router = APIRouter()


@router.post("/generate-seamless")
async def generate_seamless_endpoint(
    file: UploadFile | None = File(None),
    session_id: str | None = Form(None),
    image_base64: str | None = Form(None),
):
    data = await _resolve_image(file, session_id, image_base64)

    try:
        tile_bytes, preview_bytes, meta = create_seamless_tile(data)
    except Exception as exc:
        raise HTTPException(500, f"Seamless generation failed: {exc}") from exc

    sid = session_id or new_session_id()
    save_bytes(tile_bytes, sid, "seamless_tile.png")
    save_bytes(preview_bytes, sid, "seamless_preview.png")

    return {
        "session_id": sid,
        "tile_url": public_url(sid, "seamless_tile.png"),
        "preview_url": public_url(sid, "seamless_preview.png"),
        "tile_base64": base64.b64encode(tile_bytes).decode(),
        "preview_base64": base64.b64encode(preview_bytes).decode(),
        "metadata": meta,
    }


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

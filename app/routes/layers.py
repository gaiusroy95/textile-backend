"""Layer separation and merge endpoints."""

import asyncio
import base64
import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import get_settings
from app.services.layer_separation import auto_separate_layers, detect_swatch_regions
from app.utils.storage import new_session_id, public_url, save_bytes

router = APIRouter(prefix="/layers", tags=["layers"])
logger = logging.getLogger(__name__)


@router.post("/auto-separate")
async def auto_separate_endpoint(
    file: UploadFile | None = File(None),
    session_id: str | None = Form(None),
    input_type: str = Form("garment"),
    max_layers: int = Form(8),
):
    data = await _resolve_image(file, session_id)

    try:
        if input_type == "multi_swatch":
            pairs, meta = await asyncio.to_thread(detect_swatch_regions, data)
        else:
            pairs, meta = await asyncio.to_thread(
                auto_separate_layers, data, max_layers=min(max_layers, 12)
            )
    except Exception as exc:
        logger.exception("auto-separate failed")
        raise HTTPException(500, f"Layer separation failed: {exc}") from exc

    sid = session_id or new_session_id()
    layers = []
    for i, (layer_bytes, lmeta) in enumerate(pairs):
        fname = f"layer_{i + 1}.png"
        save_bytes(layer_bytes, sid, fname)
        item = {
            "index": i + 1,
            "name": lmeta.get("name", f"Layer {i + 1}"),
            "url": public_url(sid, fname),
        }
        if get_settings().include_base64:
            item["image_base64"] = base64.b64encode(layer_bytes).decode()
        layers.append(item)

    return {"session_id": sid, "layers": layers, "metadata": meta}


async def _resolve_image(file: UploadFile | None, session_id: str | None) -> bytes:
    if file is not None:
        data = await file.read()
        if data:
            return data

    if session_id:
        from app.config import get_settings

        for name in ("extracted.png", "original.png", "seamless_tile.png"):
            path = get_settings().storage_path / session_id / name
            if path.exists():
                return path.read_bytes()

    raise HTTPException(400, "Provide file or session_id")

"""POST /export — multi-format download (PNG, TIFF CMYK, layered PSD)."""

import asyncio
import base64
import json
import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.config import get_settings
from app.services.export_formats import export_layered_psd, export_png, export_tiff_cmyk
from app.utils.storage import new_session_id, public_url, save_bytes

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/export")
async def export_endpoint(
    file: UploadFile | None = File(None),
    image_base64: str | None = Form(None),
    session_id: str | None = Form(None),
    download: bool = Form(True),
    dpi: int = Form(300),
    format: str = Form("png"),
    layer_names: str | None = Form(None),
):
    """
    format: png | tiff | psd

    For psd, pass layer_names JSON list of filenames in session folder,
    or layer_names as JSON array of {name, file} keys — uses session storage.
    """
    fmt = format.lower().strip()
    sid = session_id or new_session_id()

    if fmt == "psd":
        return await _export_psd(sid, layer_names, dpi, download)

    data = await _resolve_image(file, image_base64, session_id)

    try:
        if fmt == "tiff":
            data = await asyncio.to_thread(export_tiff_cmyk, data, dpi)
            media_type = "image/tiff"
            filename = "textile-design.tif"
        else:
            data = await asyncio.to_thread(export_png, data, dpi)
            media_type = "image/png"
            filename = "textile-design.png"
    except Exception as exc:
        raise HTTPException(500, f"Export failed: {exc}") from exc

    save_bytes(data, sid, filename)

    if download:
        return Response(
            content=data,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return {
        "session_id": sid,
        "download_url": public_url(sid, filename),
        "format": fmt,
        "dpi": dpi,
    }


async def _export_psd(
    session_id: str | None,
    layer_names: str | None,
    dpi: int,
    download: bool,
) -> Response | dict:
    if not session_id:
        raise HTTPException(400, "session_id required for PSD export")

    settings = get_settings()
    session_path = settings.storage_path / session_id
    if not session_path.exists():
        raise HTTPException(404, "Session not found")

    files_to_load: list[str] = []
    if layer_names:
        try:
            parsed = json.loads(layer_names)
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, str):
                        files_to_load.append(item)
                    elif isinstance(item, dict) and "file" in item:
                        files_to_load.append(item["file"])
        except json.JSONDecodeError:
            files_to_load = [n.strip() for n in layer_names.split(",") if n.strip()]

    if not files_to_load:
        files_to_load = sorted(
            p.name
            for p in session_path.glob("*.png")
            if p.name not in ("seamless_preview.png",)
        )

    layers: list[tuple[str, bytes]] = []
    for fname in files_to_load:
        path = session_path / fname
        if path.is_file():
            name = fname.replace(".png", "").replace("_", " ")
            layers.append((name, path.read_bytes()))

    if not layers:
        raise HTTPException(400, "No layers found for PSD export")

    try:
        data, filename, media_type = await asyncio.to_thread(
            export_layered_psd, layers, dpi
        )
    except Exception as exc:
        raise HTTPException(500, f"PSD export failed: {exc}") from exc

    save_bytes(data, session_id, filename)

    if download:
        return Response(
            content=data,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return {
        "session_id": session_id,
        "download_url": public_url(session_id, filename),
        "format": "psd",
        "layer_count": len(layers),
    }


async def _resolve_image(
    file: UploadFile | None,
    image_base64: str | None,
    session_id: str | None,
) -> bytes:
    if file is not None:
        data = await file.read()
        if data:
            return data

    if image_base64:
        return base64.b64decode(image_base64)

    if session_id:
        from app.config import get_settings

        for name in ("export_final.png", "extracted.png", "seamless_tile.png"):
            path = get_settings().storage_path / session_id / name
            if path.exists():
                return path.read_bytes()

    raise HTTPException(400, "Provide file or image_base64 or session_id")

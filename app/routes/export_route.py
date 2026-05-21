"""POST /export — save and return downloadable PNG."""

import base64

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.utils.png_dpi import set_png_dpi
from app.utils.storage import new_session_id, public_url, save_bytes

router = APIRouter()


@router.post("/export")
async def export_endpoint(
    file: UploadFile | None = File(None),
    image_base64: str | None = Form(None),
    session_id: str | None = Form(None),
    download: bool = Form(True),
    dpi: int = Form(300),
):
    data = await _resolve_image(file, image_base64)
    if dpi > 0:
        data = set_png_dpi(data, min(dpi, 600))

    sid = session_id or new_session_id()
    filename = "export_final.png"
    save_bytes(data, sid, filename)

    if download:
        return Response(
            content=data,
            media_type="image/png",
            headers={
                "Content-Disposition": 'attachment; filename="textile-design.png"',
                "X-Session-Id": sid,
            },
        )

    return {
        "session_id": sid,
        "download_url": public_url(sid, filename),
        "image_base64": base64.b64encode(data).decode(),
    }


async def _resolve_image(
    file: UploadFile | None,
    image_base64: str | None,
) -> bytes:
    if file is not None:
        data = await file.read()
        if data:
            return data

    if image_base64:
        return base64.b64decode(image_base64)

    raise HTTPException(400, "Provide file or image_base64")

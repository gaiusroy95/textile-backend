"""POST /generate-variations — AI textile style variations."""

import base64

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.services.ai_generation import generate_variations
from app.utils.storage import new_session_id, public_url, save_bytes

router = APIRouter()


class VariationsJsonBody(BaseModel):
    session_id: str | None = None
    image_base64: str | None = None
    prompt: str | None = None
    count: int = 3


@router.post("/generate-variations")
async def generate_variations_endpoint(
    file: UploadFile | None = File(None),
    session_id: str | None = Form(None),
    image_base64: str | None = Form(None),
    prompt: str | None = Form(None),
    count: int = Form(3),
):
    data = await _resolve_image(file, session_id, image_base64)

    try:
        images, provider = await generate_variations(data, prompt=prompt, count=min(count, 6))
    except Exception as exc:
        raise HTTPException(500, f"Variation generation failed: {exc}") from exc

    from app.config import get_settings

    settings = get_settings()
    sid = session_id or new_session_id()
    variations = []
    for i, img_bytes in enumerate(images):
        fname = f"variation_{i + 1}.png"
        save_bytes(img_bytes, sid, fname)
        item: dict = {
            "index": i + 1,
            "url": public_url(sid, fname),
        }
        if settings.include_base64:
            item["image_base64"] = base64.b64encode(img_bytes).decode()
        variations.append(item)

    return {
        "session_id": sid,
        "provider": provider,
        "prompt_used": prompt,
        "variations": variations,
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
        from app.config import get_settings

        for name in ("seamless_tile.png", "extracted.png"):
            path = get_settings().storage_path / session_id / name
            if path.exists():
                return path.read_bytes()

    raise HTTPException(400, "Provide file, image_base64, or valid session_id")

"""
AI textile variation generation via HuggingFace or Stability AI APIs.

Falls back to OpenCV-based stylized variations when no API key is configured
(demo mode for offline MVP presentations).
"""

import base64
import logging
from io import BytesIO

import cv2
import httpx
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

from app.config import get_settings
from app.utils.image_io import bytes_to_pil, pil_to_bytes

logger = logging.getLogger(__name__)

TEXTILE_PROMPT_SUFFIX = (
    ", seamless textile pattern, fabric texture, high detail, "
    "fashion textile design, flat repeat, studio lighting"
)


async def generate_variations(
    image_bytes: bytes,
    prompt: str | None = None,
    count: int = 3,
) -> tuple[list[bytes], str]:
    """
    Generate textile-style image variations.

    Returns list of PNG bytes and provider name.
    """
    settings = get_settings()
    user_prompt = prompt or "luxury woven textile pattern, intricate fabric texture"
    full_prompt = user_prompt + TEXTILE_PROMPT_SUFFIX

    if settings.hf_api_token:
        try:
            images = await _generate_hf(image_bytes, full_prompt, count)
            return images, "huggingface"
        except Exception as exc:
            logger.warning("HF generation failed: %s", exc)

    if settings.stability_api_key:
        try:
            images = await _generate_stability(image_bytes, full_prompt, count)
            return images, "stability"
        except Exception as exc:
            logger.warning("Stability generation failed: %s", exc)

    # Demo fallback — procedural color/texture variations
    images = _demo_variations(image_bytes, count)
    return images, "demo_procedural"


async def _generate_hf(image_bytes: bytes, prompt: str, count: int) -> list[bytes]:
    """HuggingFace Inference API — image-to-image style."""
    settings = get_settings()
    model = settings.hf_model
    url = f"https://api-inference.huggingface.co/models/{model}"

    b64 = base64.b64encode(image_bytes).decode()
    headers = {"Authorization": f"Bearer {settings.hf_api_token}"}

    results: list[bytes] = []
    async with httpx.AsyncClient(timeout=120.0) as client:
        for i in range(count):
            payload = {
                "inputs": prompt + f", variation {i + 1}",
                "parameters": {
                    "negative_prompt": "blurry, low quality, watermark, text, logo",
                    "num_inference_steps": 30,
                    "guidance_scale": 7.5,
                },
            }
            # img2img models accept image in parameters on some endpoints
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                # Try text-to-image fallback for same model
                resp = await client.post(
                    url,
                    headers=headers,
                    json={"inputs": payload["inputs"]},
                )
            resp.raise_for_status()
            results.append(resp.content)
    return results[:count]


async def _generate_stability(image_bytes: bytes, prompt: str, count: int) -> list[bytes]:
    """Stability AI image-to-image endpoint."""
    settings = get_settings()
    url = f"{settings.stability_api_host}/v2beta/stable-image/generate/sd3"

    results: list[bytes] = []
    async with httpx.AsyncClient(timeout=120.0) as client:
        for i in range(count):
            files = {
                "image": ("fabric.png", image_bytes, "image/png"),
            }
            data = {
                "prompt": prompt + f", variation {i + 1}",
                "mode": "image-to-image",
                "strength": 0.65,
                "output_format": "png",
            }
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.stability_api_key}",
                    "Accept": "image/*",
                },
                files=files,
                data=data,
            )
            resp.raise_for_status()
            results.append(resp.content)
    return results[:count]


def _demo_variations(image_bytes: bytes, count: int) -> list[bytes]:
    """
    Procedural demo variations when no API key is set.
    Applies color grading + subtle texture transforms so the UI remains functional.
    """
    base = bytes_to_pil(image_bytes).convert("RGBA")
    results = []

    transforms = [
        {"hue": 1.05, "sat": 1.2, "bright": 1.0, "label": "warm"},
        {"hue": 0.92, "sat": 1.1, "bright": 1.05, "label": "cool"},
        {"hue": 1.0, "sat": 0.85, "bright": 0.95, "label": "muted"},
    ]

    arr = np.array(base.convert("RGB"))
    hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV).astype(np.float32)

    for i in range(count):
        t = transforms[i % len(transforms)]
        hsv_copy = hsv.copy()
        hsv_copy[:, :, 0] = np.clip(hsv_copy[:, :, 0] * t["hue"], 0, 179)
        hsv_copy[:, :, 1] = np.clip(hsv_copy[:, :, 1] * t["sat"], 0, 255)
        hsv_copy[:, :, 2] = np.clip(hsv_copy[:, :, 2] * t["bright"], 0, 255)
        rgb = cv2.cvtColor(hsv_copy.astype(np.uint8), cv2.COLOR_HSV2RGB)

        pil = Image.fromarray(rgb)
        if i == 1:
            pil = pil.filter(ImageFilter.DETAIL)
        elif i == 2:
            pil = pil.filter(ImageFilter.SMOOTH_MORE)

        pil = ImageEnhance.Contrast(pil).enhance(1.1 + i * 0.05)
        results.append(pil_to_bytes(pil.convert("RGBA"), "PNG"))

    return results

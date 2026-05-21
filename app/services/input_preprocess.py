"""Input-type hints for extraction pipeline."""

from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageEnhance

# garment | flat_design | swatch | paper_scan | reference | multi_swatch
INPUT_TYPES = frozenset(
    {
        "garment",
        "flat_design",
        "swatch",
        "paper_scan",
        "reference",
        "multi_swatch",
    }
)


def normalize_input_type(value: str | None) -> str:
    if value and value in INPUT_TYPES:
        return value
    return "garment"


def max_dimension_for_input(input_type: str, default: int) -> int:
    """Tighter limits on low-memory hosts; larger for flat scans."""
    caps = {
        "garment": default,
        "flat_design": min(default, 1280),
        "swatch": min(default, 1024),
        "paper_scan": min(default, 1536),
        "reference": min(default, 1280),
        "multi_swatch": min(default, 1536),
    }
    return caps.get(input_type, default)


def preprocess_for_input(pil: Image.Image, input_type: str) -> Image.Image:
    """Lightweight preprocessing per input category."""
    img = pil.convert("RGBA")

    if input_type == "paper_scan":
        # Boost contrast for photographed paper designs
        rgb = img.convert("RGB")
        rgb = ImageEnhance.Contrast(rgb).enhance(1.15)
        rgb = ImageEnhance.Sharpness(rgb).enhance(1.1)
        img = rgb.convert("RGBA")

    elif input_type in ("reference", "flat_design"):
        rgb = img.convert("RGB")
        rgb = ImageEnhance.Color(rgb).enhance(1.08)
        img = rgb.convert("RGBA")

    elif input_type == "multi_swatch":
        # Mild denoise for busy multi-swatch photos
        arr = np.array(img.convert("RGB"))
        arr = cv2.bilateralFilter(arr, 5, 50, 50)
        img = Image.fromarray(arr).convert("RGBA")

    # Swatch / garment: default path (rembg or opencv handles later)
    return img


def pil_rgba_to_bytes(pil: Image.Image) -> bytes:
    from io import BytesIO

    buf = BytesIO()
    pil.save(buf, format="PNG", optimize=True)
    return buf.getvalue()

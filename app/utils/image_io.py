"""Image I/O helpers — bytes, PIL, OpenCV conversions."""

from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageOps


def bytes_to_pil(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data)).convert("RGBA")


def pil_to_bytes(img: Image.Image, fmt: str = "PNG") -> bytes:
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def pil_to_cv2(img: Image.Image) -> np.ndarray:
    arr = np.array(img.convert("RGB"))
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


def cv2_to_pil(bgr: np.ndarray) -> Image.Image:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)


def bytes_to_cv2(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def cv2_to_png_bytes(bgr: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", bgr)
    if not ok:
        raise ValueError("Failed to encode image to PNG")
    return buf.tobytes()


def prepare_image_bytes(data: bytes, max_dimension: int) -> bytes:
    """
    Resize large uploads before ML/CV work.
    Critical on low-CPU hosts (e.g. Render free tier).
    """
    if max_dimension <= 0:
        return data

    img = ImageOps.exif_transpose(Image.open(BytesIO(data)))
    img = img.convert("RGBA")
    w, h = img.size
    longest = max(w, h)
    if longest <= max_dimension:
        buf = BytesIO()
        img.save(buf, format="PNG", optimize=True)
        return buf.getvalue()

    scale = max_dimension / longest
    new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
    img = img.resize(new_size, Image.Resampling.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()

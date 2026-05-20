"""
Seamless textile tile generation using OpenCV offset tiling and seam healing.
"""

import cv2
import numpy as np
from PIL import Image

from app.utils.image_io import bytes_to_pil, pil_to_bytes, pil_to_cv2


def _heal_seams(bgr: np.ndarray) -> np.ndarray:
    """Inpaint center cross seams after offset tiling."""
    h, w = bgr.shape[:2]
    cx, cy = w // 2, h // 2
    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.line(mask, (cx - 2, 0), (cx + 2, h), 255, 5)
    cv2.line(mask, (0, cy - 2), (w, cy + 2), 255, 5)
    return cv2.inpaint(bgr, mask, 7, cv2.INPAINT_TELEA)


def create_seamless_tile(image_bytes: bytes, tile_size: int = 512) -> tuple[bytes, bytes, dict]:
    """
    Create a seamless repeatable textile tile.

    Returns:
        - tile PNG bytes (single repeat unit)
        - preview PNG bytes (2x2 tiled preview)
        - metadata
    """
    pil = bytes_to_pil(image_bytes)
    # Flatten onto white for processing (preserve texture)
    bg = Image.new("RGBA", pil.size, (255, 255, 255, 255))
    bg.paste(pil, mask=pil.split()[3])
    bgr = pil_to_cv2(bg.convert("RGB"))

    h, w = bgr.shape[:2]
    side = min(h, w, tile_size)
    cy, cx = h // 2, w // 2
    half = side // 2
    crop = bgr[cy - half : cy + half, cx - half : cx + half]

    # Offset by half — classic seamless technique
    offset_x = side // 2
    offset_y = side // 2
    M = np.float32([[1, 0, -offset_x], [0, 1, -offset_y]])
    shifted = cv2.warpAffine(crop, M, (side, side), borderMode=cv2.BORDER_WRAP)

    healed = _heal_seams(shifted)

    # Build 2x2 preview
    preview = np.tile(healed, (2, 2, 1))

    tile_bytes = _encode_png(healed)
    preview_bytes = _encode_png(preview)

    meta = {"tile_size": side, "preview_grid": "2x2"}
    return tile_bytes, preview_bytes, meta


def _encode_png(bgr: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", bgr)
    if not ok:
        raise ValueError("PNG encode failed")
    return buf.tobytes()

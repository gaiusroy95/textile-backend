"""Heuristic watermark reduction using inpainting."""

from __future__ import annotations

import logging

import cv2
import numpy as np
from PIL import Image

from app.utils.image_io import bytes_to_pil, pil_to_bytes, pil_to_cv2, prepare_image_bytes

logger = logging.getLogger(__name__)


def reduce_watermark(image_bytes: bytes, max_dimension: int = 1280) -> tuple[bytes, dict]:
    """
    Detect semi-transparent corner/center text-like regions and inpaint.
    Best-effort for stock/watermarked reference images.
    """
    prepared = prepare_image_bytes(image_bytes, max_dimension)
    bgr = pil_to_cv2(bytes_to_pil(prepared).convert("RGB"))
    h, w = bgr.shape[:2]

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    # High local contrast + mid brightness often indicates watermark text
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    lap = np.abs(lap)
    lap = cv2.normalize(lap, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    _, mask = cv2.threshold(lap, 200, 255, cv2.THRESH_BINARY)

    # Focus on corners and edges where watermarks usually sit
    border = max(8, min(h, w) // 8)
    corner_mask = np.zeros((h, w), dtype=np.uint8)
    corner_mask[:border, :] = 255
    corner_mask[-border:, :] = 255
    corner_mask[:, :border] = 255
    corner_mask[:, -border:] = 255

    mask = cv2.bitwise_and(mask, corner_mask)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.dilate(mask, kernel, iterations=2)

    if mask.sum() < 500:
        # No significant watermark pattern detected — return original
        return prepared, {"applied": False, "reason": "no_watermark_detected"}

    result = cv2.inpaint(bgr, mask, 5, cv2.INPAINT_TELEA)
    out_bytes = pil_to_bytes(Image.fromarray(cv2.cvtColor(result, cv2.COLOR_BGR2RGB)), "PNG")
    logger.info("watermark inpaint applied, mask_pixels=%s", int(mask.sum() / 255))
    return out_bytes, {"applied": True, "mask_pixels": int(mask.sum() / 255)}

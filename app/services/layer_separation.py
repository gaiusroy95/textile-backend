"""
Automatic color-region layer separation (OpenCV K-means).
Produces separate RGBA layers for textile editing workflows.
"""

from __future__ import annotations

import logging

import cv2
import numpy as np
from PIL import Image

from app.utils.image_io import bytes_to_pil, pil_to_bytes, pil_to_cv2, prepare_image_bytes

logger = logging.getLogger(__name__)


def _mask_to_rgba_layer(bgr: np.ndarray, mask: np.ndarray, name: str) -> tuple[bytes, dict]:
    rgba = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    rgba[:, :, 3] = mask
    pil = Image.fromarray(cv2.cvtColor(rgba, cv2.COLOR_BGRA2RGBA))
    return pil_to_bytes(pil, "PNG"), {"name": name, "pixels": int(mask.sum() / 255)}


def auto_separate_layers(
    image_bytes: bytes,
    max_layers: int = 8,
    max_dimension: int = 1280,
) -> tuple[list[tuple[bytes, dict]], dict]:
    """
    Split image into color-based layers.

    Returns list of (png_bytes, layer_meta) and summary metadata.
    """
    prepared = prepare_image_bytes(image_bytes, max_dimension)
    bgr = pil_to_cv2(bytes_to_pil(prepared).convert("RGB"))

    h, w = bgr.shape[:2]
    pixels = bgr.reshape(-1, 3).astype(np.float32)
    k = max(2, min(max_layers, 8))

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, centers = cv2.kmeans(
        pixels, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS
    )
    labels = labels.reshape(h, w)

    layers: list[tuple[bytes, dict]] = []
    for i in range(k):
        mask = (labels == i).astype(np.uint8) * 255
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

        area = int(mask.sum() / 255)
        if area < (h * w) * 0.01:
            continue

        color = centers[i].astype(int)
        name = f"Color layer {len(layers) + 1} (RGB {color[2]},{color[1]},{color[0]})"
        layer_bytes, meta = _mask_to_rgba_layer(bgr, mask, name)
        meta["cluster"] = int(i)
        layers.append((layer_bytes, meta))

    # Sort largest regions first
    layers.sort(key=lambda x: x[1].get("pixels", 0), reverse=True)

    meta = {"layer_count": len(layers), "method": "kmeans_color", "clusters": k}
    logger.info("auto_separate_layers: %s layers from %sx%s", len(layers), w, h)
    return layers, meta


def detect_swatch_regions(
    image_bytes: bytes,
    max_swatches: int = 12,
    max_dimension: int = 1536,
) -> tuple[list[tuple[bytes, dict]], dict]:
    """Detect rectangular swatch-like regions in a multi-swatch photo."""
    prepared = prepare_image_bytes(image_bytes, max_dimension)
    bgr = pil_to_cv2(bytes_to_pil(prepared).convert("RGB"))
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 40, 120)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=2)

    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    h, w = bgr.shape[:2]
    min_area = (h * w) * 0.005
    max_area = (h * w) * 0.45

    boxes: list[tuple[int, int, int, int, float]] = []
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        area = bw * bh
        if area < min_area or area > max_area:
            continue
        aspect = bw / max(bh, 1)
        if aspect < 0.25 or aspect > 4.0:
            continue
        boxes.append((x, y, bw, bh, float(area)))

    boxes.sort(key=lambda b: b[4], reverse=True)
    boxes = boxes[:max_swatches]

    layers: list[tuple[bytes, dict]] = []
    for i, (x, y, bw, bh, _) in enumerate(boxes):
        mask = np.zeros((h, w), dtype=np.uint8)
        mask[y : y + bh, x : x + bw] = 255
        crop = bgr[y : y + bh, x : x + bw]
        rgba = cv2.cvtColor(crop, cv2.COLOR_BGR2BGRA)
        pil = Image.fromarray(cv2.cvtColor(rgba, cv2.COLOR_BGRA2RGBA))
        layers.append(
            (
                pil_to_bytes(pil, "PNG"),
                {"name": f"Swatch {i + 1}", "bbox": [x, y, bw, bh]},
            )
        )

    return layers, {"layer_count": len(layers), "method": "swatch_contours"}

"""
Fabric region extraction from garment images.

Pipeline: optional rembg → mask segmentation → perspective normalize.
On low-memory hosts (Render 512MB), set USE_REMBG=false for OpenCV-only mode.
"""

import gc
import logging

import cv2
import numpy as np
from PIL import Image

from app.config import get_settings
from app.utils.image_io import bytes_to_pil, pil_to_bytes, pil_to_cv2, prepare_image_bytes
from app.utils.perspective import normalize_fabric_region

logger = logging.getLogger(__name__)

_sam_predictor = None


def _try_load_sam():
    """Lazy-load Segment Anything Model if enabled."""
    global _sam_predictor
    settings = get_settings()
    if not settings.enable_sam or not settings.sam_checkpoint_path:
        return None
    if _sam_predictor is not None:
        return _sam_predictor
    try:
        from segment_anything import SamAutomaticMaskGenerator, sam_model_registry

        sam = sam_model_registry["vit_b"](checkpoint=settings.sam_checkpoint_path)
        _sam_predictor = SamAutomaticMaskGenerator(sam)
        logger.info("SAM model loaded for fabric segmentation")
        return _sam_predictor
    except Exception as exc:
        logger.warning("SAM unavailable, using fallback segmentation: %s", exc)
        return None


def _segment_with_sam(bgr: np.ndarray) -> np.ndarray | None:
    """Use SAM to pick the largest texture-like mask."""
    generator = _try_load_sam()
    if generator is None:
        return None

    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    masks = generator.generate(rgb)
    if not masks:
        return None

    masks.sort(key=lambda m: m["area"], reverse=True)
    best = masks[0]["segmentation"].astype(np.uint8) * 255
    return best


def _segment_opencv(rgba: Image.Image) -> np.ndarray:
    """Lightweight fabric mask without rembg (low RAM)."""
    arr = np.array(rgba.convert("RGB"))
    bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    sat = hsv[:, :, 1]
    _, mask = cv2.threshold(sat, 40, 255, cv2.THRESH_BINARY)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

    # Keep largest region to drop background noise
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        cleaned = np.zeros_like(mask)
        cv2.drawContours(cleaned, [largest], -1, 255, cv2.FILLED)
        mask = cleaned

    return mask


def _segment_fallback(rgba: Image.Image) -> np.ndarray:
    """Color/alpha based fabric mask when SAM is not available."""
    arr = np.array(rgba)
    alpha = arr[:, :, 3]

    mask = (alpha > 30).astype(np.uint8) * 255

    if mask.sum() < 1000:
        return _segment_opencv(rgba)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
    return mask


def extract_fabric(image_bytes: bytes, input_type: str = "garment") -> tuple[bytes, dict]:
    """
    Extract fabric pattern from uploaded garment image.

    Returns transparent PNG bytes and metadata dict.
    """
    from app.services.input_preprocess import (
        max_dimension_for_input,
        normalize_input_type,
        pil_rgba_to_bytes,
        preprocess_for_input,
    )

    settings = get_settings()
    kind = normalize_input_type(input_type)
    max_dim = max_dimension_for_input(kind, settings.max_image_dimension)

    prepared = prepare_image_bytes(image_bytes, max_dim)
    rgba_pre = preprocess_for_input(bytes_to_pil(prepared), kind)
    prepared = pil_rgba_to_bytes(rgba_pre)

    if settings.use_rembg:
        from app.services.bg_removal import remove_background

        no_bg_bytes = remove_background(prepared)
        rgba = bytes_to_pil(no_bg_bytes)
        seg_method = "rembg"
    else:
        rgba = bytes_to_pil(prepared)
        seg_method = "opencv"

    bgr = pil_to_cv2(rgba)

    sam_mask = _segment_with_sam(bgr)
    if sam_mask is not None:
        mask = sam_mask
        seg_method = "sam"
    elif settings.use_rembg:
        mask = _segment_fallback(rgba)
    else:
        mask = _segment_opencv(rgba)

    normalized = normalize_fabric_region(bgr, alpha_mask=mask)

    nh, nw = normalized.shape[:2]
    mask_resized = cv2.resize(mask, (nw, nh), interpolation=cv2.INTER_NEAREST)
    rgba_out = cv2.cvtColor(normalized, cv2.COLOR_BGR2BGRA)
    rgba_out[:, :, 3] = mask_resized

    result_pil = Image.fromarray(cv2.cvtColor(rgba_out, cv2.COLOR_BGRA2RGBA))
    result_bytes = pil_to_bytes(result_pil, "PNG")

    gc.collect()

    meta = {
        "width": nw,
        "height": nh,
        "segmentation": seg_method,
        "use_rembg": settings.use_rembg,
        "input_type": kind,
    }
    return result_bytes, meta

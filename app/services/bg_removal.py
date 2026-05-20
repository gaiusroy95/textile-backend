"""Background removal using rembg (optional — not installed on Render)."""

import logging
import time
from io import BytesIO

from PIL import Image

from app.config import get_settings
from app.utils.image_io import prepare_image_bytes

logger = logging.getLogger(__name__)

_session = None


def _import_rembg():
    try:
        from rembg import new_session, remove

        return new_session, remove
    except ImportError as exc:
        raise RuntimeError(
            "rembg is not installed. Set USE_REMBG=false or pip install -r requirements.rembg.txt"
        ) from exc


def get_rembg_session():
    """Load rembg model once per process (avoids re-download / re-init per request)."""
    global _session
    if _session is None:
        new_session, _ = _import_rembg()
        settings = get_settings()
        logger.info("Loading rembg session model=%s", settings.rembg_model)
        t0 = time.perf_counter()
        _session = new_session(settings.rembg_model)
        logger.info("rembg session ready in %.1fs", time.perf_counter() - t0)
    return _session


def warmup_rembg() -> None:
    """Pre-load model at startup (skip when USE_REMBG=false)."""
    if not get_settings().use_rembg:
        logger.info("Skipping rembg warmup (USE_REMBG=false)")
        return
    get_rembg_session()


def remove_background(image_bytes: bytes) -> bytes:
    """Remove background and return transparent PNG bytes."""
    settings = get_settings()
    if not settings.use_rembg:
        raise RuntimeError("remove_background called but USE_REMBG=false")

    _, remove = _import_rembg()
    prepared = prepare_image_bytes(image_bytes, settings.max_image_dimension)

    t0 = time.perf_counter()
    result = remove(prepared, session=get_rembg_session())
    logger.info(
        "rembg inference done in %.1fs (max_dim=%s)",
        time.perf_counter() - t0,
        settings.max_image_dimension,
    )

    if isinstance(result, Image.Image):
        buf = BytesIO()
        result.save(buf, format="PNG", optimize=True)
        return buf.getvalue()
    return result

"""Multi-format export: PNG, TIFF (CMYK), layered PSD/ZIP."""

from __future__ import annotations

import io
import logging
import zipfile

import numpy as np
from PIL import Image

from app.utils.png_dpi import set_png_dpi

logger = logging.getLogger(__name__)


def export_png(image_bytes: bytes, dpi: int = 300) -> bytes:
    return set_png_dpi(image_bytes, dpi)


def export_tiff_cmyk(image_bytes: bytes, dpi: int = 300) -> bytes:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    cmyk = img.convert("CMYK")
    out = io.BytesIO()
    cmyk.save(out, format="TIFF", compression="tiff_lzw", dpi=(dpi, dpi))
    return out.getvalue()


def export_layered_psd(layers: list[tuple[str, bytes]], dpi: int = 300) -> tuple[bytes, str, str]:
    """
    Returns (file_bytes, filename, media_type).
    Uses pytoshop when installed; otherwise layered ZIP for Photoshop import.
    """
    try:
        data = _export_psd_pytoshop(layers)
        return data, "textile-design.psd", "image/vnd.adobe.photoshop"
    except Exception as exc:
        logger.warning("PSD export fallback to ZIP: %s", exc)
        data = _export_layered_zip(layers, dpi)
        return data, "textile-design-layers.zip", "application/zip"


def _export_psd_pytoshop(layers: list[tuple[str, bytes]]) -> bytes:
    from pytoshop import enums
    from pytoshop.layers import ChannelImageData, LayerRecord
    from pytoshop.user import nested_layers

    if not layers:
        raise ValueError("No layers")

    records = []
    for name, png_bytes in layers:
        img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        arr = np.array(img)
        h, w = arr.shape[:2]
        chans = [arr[:, :, i].astype(np.uint8) for i in range(4)]
        cid = ChannelImageData(image=chans, compression=enums.Compression.raw)
        records.append(
            LayerRecord(
                name=name[:255],
                top=0,
                left=0,
                bottom=h,
                right=w,
                channels=cid,
            )
        )

    psd = nested_layers(records, color_mode=enums.ColorMode.rgb)
    out = io.BytesIO()
    psd.write(out)
    return out.getvalue()


def _export_layered_zip(layers: list[tuple[str, bytes]], dpi: int) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "README.txt",
            "TextileAI layered export\n"
            f"Target DPI: {dpi}\n"
            "Import PNGs in Photoshop: File > Scripts > Load Files into Stack\n",
        )
        for i, (name, png_bytes) in enumerate(layers):
            safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)[:48]
            zf.writestr(f"layers/{i + 1:02d}_{safe}.png", png_bytes)
    return buf.getvalue()

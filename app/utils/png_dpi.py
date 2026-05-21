"""Embed print DPI metadata into PNG (pHYs chunk)."""

from io import BytesIO

from PIL import Image


def set_png_dpi(png_bytes: bytes, dpi: int = 300) -> bytes:
    if dpi <= 0:
        return png_bytes
    img = Image.open(BytesIO(png_bytes))
    out = BytesIO()
    img.save(out, format="PNG", dpi=(dpi, dpi), optimize=True)
    return out.getvalue()

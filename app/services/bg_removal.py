"""Background removal using rembg."""

from io import BytesIO

from PIL import Image
from rembg import remove


def remove_background(image_bytes: bytes) -> bytes:
    """Remove background and return transparent PNG bytes."""
    result = remove(image_bytes)
    if isinstance(result, Image.Image):
        buf = BytesIO()
        result.save(buf, format="PNG")
        return buf.getvalue()
    return result

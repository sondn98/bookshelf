from __future__ import annotations

import io

from PIL import Image


def jpeg_bytes(size: tuple[int, int] = (2400, 1200)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (40, 120, 200)).save(buf, "JPEG")
    return buf.getvalue()

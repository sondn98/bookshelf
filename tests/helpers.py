"""Test helpers shared across test modules."""

from __future__ import annotations

import io
from typing import Any

from PIL import Image


def image_bytes(fmt: str = "JPEG", size: tuple[int, int] = (64, 48), **save_kwargs: Any) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buf, fmt, **save_kwargs)
    return buf.getvalue()

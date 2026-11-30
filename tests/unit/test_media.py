from __future__ import annotations

import io
from typing import Any

import pytest
from PIL import Image

from blog import media
from tests.helpers import image_bytes

pytestmark = pytest.mark.django_db


def _process(data: bytes) -> Any:
    return media.process_upload(io.BytesIO(data), len(data))


@pytest.mark.parametrize(
    "data",
    [
        b"GIF89a" + b"\x00" * 100,
        b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        b"%PDF-1.4 not an image",
        b"",
        image_bytes("WEBP"),
        image_bytes("BMP"),
        image_bytes("JPEG")[:40],  # truncated
    ],
    ids=["gif", "svg", "pdf", "empty", "webp", "bmp", "truncated"],
)
def test_rejects_non_jpeg_png_by_signature(data: bytes) -> None:
    with pytest.raises(media.MediaRejected):
        _process(data)


def test_png_renamed_to_jpg_is_stored_as_png() -> None:
    item = _process(image_bytes("PNG"))
    assert item.file_name.endswith(".png") and item.content_type == "image/png"


def test_rejects_oversize() -> None:
    with pytest.raises(media.MediaRejected, match="10 MB"):
        media.process_upload(io.BytesIO(b"x"), media.MAX_UPLOAD_BYTES + 1)


def test_rejects_decompression_bomb(monkeypatch: Any) -> None:
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)
    with pytest.raises(media.MediaRejected, match="too large"):
        _process(image_bytes("PNG", size=(100, 100)))


def test_downscales_to_1600_no_upscale() -> None:
    big = _process(image_bytes("JPEG", size=(3200, 1000)))
    assert (big.width, big.height) == (1600, 500)
    with Image.open(media.media_path(big.file_name)) as img:
        assert img.size == (1600, 500)
    small = _process(image_bytes("PNG", size=(300, 200)))
    assert (small.width, small.height) == (300, 200)


def test_strips_exif_and_respects_orientation() -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: rotate 90° CW
    exif[0x010F] = "SecretCam"  # Make
    exif[0x8825] = {2: (10.0, 20.0, 30.0)}  # GPS info
    data = image_bytes("JPEG", size=(200, 100), exif=exif)
    item = _process(data)
    with Image.open(media.media_path(item.file_name)) as img:
        assert img.size == (100, 200)  # rotated upright
        assert not img.getexif()
        assert "exif" not in img.info
    assert b"SecretCam" not in media.media_path(item.file_name).read_bytes()


def test_stored_name_is_random_and_url() -> None:
    a, b = _process(image_bytes()), _process(image_bytes())
    assert a.file_name != b.file_name
    assert media.MEDIA_REF_RE.fullmatch(a.url)


def test_prune_orphans_respects_grace_period() -> None:
    from datetime import timedelta

    from django.utils import timezone

    from blog.models import Media

    fresh, old = _process(image_bytes()), _process(image_bytes())
    Media.objects.filter(id=old.id).update(created_at=timezone.now() - timedelta(hours=25))
    assert media.prune_orphans() == 1
    assert list(Media.objects.values_list("id", flat=True)) == [fresh.id]

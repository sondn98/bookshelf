"""Image upload processing, storage, references and cleanup (LLD §7, FR-27)."""

from __future__ import annotations

import contextlib
import logging
import os
import re
import secrets
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import IO

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError

from blog.models import Media, Post

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_EDGE = 1600
ORPHAN_GRACE = timedelta(hours=24)
Image.MAX_IMAGE_PIXELS = 40_000_000

_FORMATS = {"JPEG": (".jpg", "image/jpeg"), "PNG": (".png", "image/png")}
MEDIA_REF_RE = re.compile(r"/media/([0-9a-f]{32}\.(?:jpg|png))")


class MediaRejected(Exception):
    """The upload is not an acceptable image. `str(exc)` is safe to show to the admin."""


def media_path(file_name: str) -> Path:
    return Path(settings.MEDIA_ROOT) / file_name


def process_upload(fileobj: IO[bytes], size: int) -> Media:
    """Validate by signature, downscale to ≤ 1600 px, re-encode (drops metadata), store."""
    if size > MAX_UPLOAD_BYTES:
        raise MediaRejected("Image is larger than 10 MB.")
    try:
        with Image.open(fileobj) as img:
            if img.format not in _FORMATS:
                raise MediaRejected("Only JPEG and PNG images are allowed.")
            fmt = img.format
            img.load()
            image = ImageOps.exif_transpose(img)
    except MediaRejected:
        raise
    except Image.DecompressionBombError as exc:
        raise MediaRejected("Image dimensions are too large.") from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise MediaRejected("File is not a valid JPEG or PNG image.") from exc

    image.thumbnail((MAX_EDGE, MAX_EDGE))
    ext, content_type = _FORMATS[fmt]
    file_name = secrets.token_hex(16) + ext
    target = media_path(file_name)

    fd, tmp_name = tempfile.mkstemp(dir=settings.MEDIA_ROOT, prefix=".upload-")
    try:
        with os.fdopen(fd, "wb") as out:
            if fmt == "JPEG":
                if image.mode not in ("RGB", "L"):
                    image = image.convert("RGB")
                image.save(out, "JPEG", quality=85, optimize=True, progressive=True)
            else:
                image.save(out, "PNG", optimize=True)
        os.replace(tmp_name, target)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise

    media = Media.objects.create(
        file_name=file_name,
        content_type=content_type,
        width=image.width,
        height=image.height,
        size_bytes=target.stat().st_size,
    )
    logger.info("media stored", extra={"media_id": media.id, "bytes": media.size_bytes})
    return media


def sync_post_media(post: Post) -> None:
    """Record every media file the post references (body + cover) for cleanup."""
    names = set(MEDIA_REF_RE.findall(post.body_html))
    ids = set(Media.objects.filter(file_name__in=names).values_list("id", flat=True))
    if post.cover_id:
        ids.add(post.cover_id)
    post.media.set(ids)


def _delete_media(items: list[Media]) -> None:
    names = [m.file_name for m in items]
    Media.objects.filter(id__in=[m.id for m in items]).delete()

    def unlink() -> None:
        for name in names:
            with contextlib.suppress(FileNotFoundError):
                media_path(name).unlink()

    transaction.on_commit(unlink)


def delete_unreferenced(media_ids: set[int]) -> None:
    """Delete media (rows + files) from `media_ids` that no post references any more."""
    items = list(Media.objects.filter(id__in=media_ids, posts__isnull=True))
    if items:
        _delete_media(items)


def prune_orphans() -> int:
    """Delete uploads never saved into any post and older than the grace period (FA-L5)."""
    cutoff = timezone.now() - ORPHAN_GRACE
    items = list(Media.objects.filter(posts__isnull=True, created_at__lt=cutoff))
    if items:
        _delete_media(items)
    return len(items)

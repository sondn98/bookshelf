"""Post lifecycle services shared by the admin views and the importer (LLD §8, FR-20–25)."""

from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from blog import media, search
from blog.content import prepare_body
from blog.models import Media, Post, Section, Tag
from blog.slugs import make_slug

logger = logging.getLogger(__name__)

MAX_TAGS = 10
MAX_TAG_LENGTH = 50


class TagError(ValueError):
    """Invalid tag input; the message is shown to the admin."""


def parse_tags(raw: str | list[str]) -> list[str]:
    """Split, trim, collapse whitespace, de-duplicate case-insensitively (FR-25)."""
    parts = raw if isinstance(raw, list) else raw.split(",")
    seen: dict[str, str] = {}
    for part in parts:
        name = " ".join(str(part).split())
        if not name:
            continue
        if len(name) > MAX_TAG_LENGTH:
            raise TagError(f"Tags must be at most {MAX_TAG_LENGTH} characters.")
        if not make_slug(name):
            raise TagError(f"Tag “{name}” needs at least one letter or digit A–Z/0–9.")
        seen.setdefault(name.lower(), name)
    if len(seen) > MAX_TAGS:
        raise TagError(f"At most {MAX_TAGS} tags per post.")
    return list(seen.values())


def _resolve_tags(names: list[str]) -> list[Tag]:
    tags = []
    for name in names:
        slug = make_slug(name)
        tag = Tag.objects.filter(slug=slug).first()
        if tag is None:
            tag = Tag.objects.create(name=name, slug=slug)
        tags.append(tag)
    return tags


def _prune_tags() -> None:
    Tag.objects.filter(posts__isnull=True).delete()


def unique_slug(base: str, exclude_id: int | None = None) -> str:
    """`base`, or `base-2`, `base-3`, … whichever is free (import clashes, FR-30)."""
    candidate, n = base, 2
    others = Post.objects.all() if exclude_id is None else Post.objects.exclude(id=exclude_id)
    while others.filter(slug=candidate).exists():
        suffix = f"-{n}"
        candidate = base[: 80 - len(suffix)].rstrip("-") + suffix
        n += 1
    return candidate


@dataclass
class PostData:
    title: str
    slug: str  # "" → derived from the title
    section: Section
    summary: str
    tags: list[str]
    body: str
    cover: Media | None
    published_at: datetime | None = None


def save_post(post: Post | None, data: PostData, *, publish_now: bool = False) -> Post:
    """Create (post=None) or update a post: sanitize, tags, media refs, search index."""
    with transaction.atomic():
        creating = post is None
        if post is None:
            post = Post(status=Post.Status.DRAFT)
        old_media = set(post.media.values_list("id", flat=True)) if not creating else set()

        post.title = data.title
        post.section = data.section
        post.summary = data.summary
        post.body_html = prepare_body(data.body)
        post.cover = data.cover
        if data.published_at is not None:
            post.published_at = data.published_at
        if publish_now:
            post.status = Post.Status.PUBLISHED
            post.published_at = post.published_at or timezone.now()

        slug = data.slug or make_slug(data.title)
        post.slug = slug or f"tmp-{secrets.token_hex(8)}"
        post.save()
        if not slug:
            post.slug = unique_slug(f"post-{post.id}", exclude_id=post.id)
            post.save(update_fields=["slug"])

        post.tags.set(_resolve_tags(data.tags))
        media.sync_post_media(post)
        _prune_tags()
        media.delete_unreferenced(old_media)
        media.prune_orphans()
        search.index_post(post)

    logger.info("post created" if creating else "post updated", extra={"post_id": post.id, "slug": post.slug})
    return post


def publish(post: Post) -> None:
    with transaction.atomic():
        post.status = Post.Status.PUBLISHED
        if post.published_at is None:
            post.published_at = timezone.now()
        post.save(update_fields=["status", "published_at", "updated_at"])
        search.index_post(post)
    logger.info("post published", extra={"post_id": post.id, "slug": post.slug})


def unpublish(post: Post) -> None:
    with transaction.atomic():
        post.status = Post.Status.DRAFT
        post.save(update_fields=["status", "updated_at"])
        search.index_post(post)
    logger.info("post unpublished", extra={"post_id": post.id, "slug": post.slug})


def delete_post(post: Post) -> None:
    post_id, slug = post.id, post.slug
    with transaction.atomic():
        media_ids = set(post.media.values_list("id", flat=True))
        search.unindex_post(post_id)
        post.delete()
        _prune_tags()
        media.delete_unreferenced(media_ids)
        media.prune_orphans()
    logger.info("post deleted", extra={"post_id": post_id, "slug": slug})

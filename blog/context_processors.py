"""Template context shared by every page: site settings + dynamic navigation (FR-5)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.db.models import Count, Q
from django.http import HttpRequest

from blog.models import Post, Section


def nav_sections() -> list[Section]:
    sections = Section.objects.annotate(
        published_count=Count("posts", filter=Q(posts__status=Post.Status.PUBLISHED))
    ).order_by("position", "name")
    return [s for s in sections if not (s.is_system and s.published_count == 0)]


def site(request: HttpRequest) -> dict[str, Any]:
    return {
        "site_title": settings.BOOKSHELF_SITE_TITLE,
        "site_description": settings.BOOKSHELF_SITE_DESCRIPTION,
        "site_url": settings.BOOKSHELF_SITE_URL,
        "nav_sections": nav_sections(),
    }

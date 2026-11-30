"""sitemap.xml (FR-8): home, sections, tags with published posts, published posts."""

from __future__ import annotations

from datetime import datetime

from django.contrib.sitemaps import Sitemap
from django.db.models import QuerySet

from blog.models import Post, Section, Tag


class HomeSitemap(Sitemap):  # type: ignore[type-arg]
    def items(self) -> list[str]:
        return ["/"]

    def location(self, item: str) -> str:
        return item


class SectionSitemap(Sitemap):  # type: ignore[type-arg]
    def items(self) -> QuerySet[Section]:
        return Section.objects.order_by("position", "name")


class TagSitemap(Sitemap):  # type: ignore[type-arg]
    def items(self) -> QuerySet[Tag]:
        return Tag.objects.filter(posts__status=Post.Status.PUBLISHED).distinct().order_by("slug")


class PostSitemap(Sitemap):  # type: ignore[type-arg]
    def items(self) -> QuerySet[Post]:
        return Post.objects.published().order_by("-published_at")

    def lastmod(self, item: Post) -> datetime:
        return item.updated_at


SITEMAPS = {"home": HomeSitemap, "sections": SectionSitemap, "tags": TagSitemap, "posts": PostSitemap}

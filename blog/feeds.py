"""Site-wide Atom feed (FR-7)."""

from __future__ import annotations

from datetime import datetime

from django.conf import settings
from django.contrib.syndication.views import Feed
from django.db.models import QuerySet
from django.utils.feedgenerator import Atom1Feed

from blog.models import Post

FEED_SIZE = 20


class LatestPostsFeed(Feed):  # type: ignore[type-arg]
    feed_type = Atom1Feed
    link = "/"

    def title(self) -> str:
        return str(settings.BOOKSHELF_SITE_TITLE)

    def subtitle(self) -> str:
        return str(settings.BOOKSHELF_SITE_DESCRIPTION)

    def items(self) -> QuerySet[Post]:
        return Post.objects.published().order_by("-published_at", "-id")[:FEED_SIZE]

    def item_title(self, item: Post) -> str:
        return item.title

    def item_description(self, item: Post) -> str:
        return item.summary

    def item_pubdate(self, item: Post) -> datetime | None:
        return item.published_at

    def item_updateddate(self, item: Post) -> datetime:
        return item.updated_at

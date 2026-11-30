"""Full-text search over published posts with SQLite FTS5 (LLD §2, FR-6).

The index holds published posts only and is updated in the caller's
transaction by `blog.posts`.
"""

from __future__ import annotations

import re

from django.db import connection

from blog.content import html_to_text
from blog.models import Post

MAX_QUERY_LENGTH = 100
MAX_TERMS = 10
_WORD_RE = re.compile(r"\w+", re.UNICODE)


def unindex_post(post_id: int) -> None:
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM post_search WHERE rowid = %s", [post_id])


def index_post(post: Post) -> None:
    """(Re)index a post; unpublished posts are removed from the index."""
    unindex_post(post.id)
    if not post.is_published:
        return
    tags = " ".join(post.tags.values_list("name", flat=True))
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO post_search (rowid, title, summary, body, tags) VALUES (%s, %s, %s, %s, %s)",
            [post.id, post.title, post.summary, html_to_text(post.body_html), tags],
        )


def build_match_expression(query: str) -> str:
    """Turn free text into a safe FTS5 expression: every word quoted, prefix-matched, ANDed.

    FTS5 operators and syntax characters in user input therefore have no effect.
    """
    terms = _WORD_RE.findall(query[:MAX_QUERY_LENGTH])[:MAX_TERMS]
    return " ".join(f'"{term}"*' for term in terms)


def search_ids(query: str) -> list[int]:
    """Post ids matching `query`, best match first."""
    expression = build_match_expression(query)
    if not expression:
        return []
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT rowid FROM post_search WHERE post_search MATCH %s "
            "ORDER BY bm25(post_search, 10.0, 5.0, 1.0, 3.0) LIMIT 500",
            [expression],
        )
        return [row[0] for row in cursor.fetchall()]

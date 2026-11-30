"""Slug rules (LLD §8): ASCII `[a-z0-9-]`, ≤ 80 chars, Latin transliteration."""

from __future__ import annotations

import re

from django.utils.text import slugify

MAX_SLUG_LENGTH = 80
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"  # plain group: also valid for the sqlite3 CLI regexp
SLUG_RE = re.compile(SLUG_PATTERN)

# Characters NFKD can't decompose to ASCII; Django's slugify would drop them.
_REPLACEMENTS = str.maketrans(
    {
        "đ": "d",
        "Đ": "D",
        "ß": "ss",
        "æ": "ae",
        "Æ": "AE",
        "ø": "o",
        "Ø": "O",
        "ł": "l",
        "Ł": "L",
        "þ": "th",
        "Þ": "TH",
        "œ": "oe",
        "Œ": "OE",
    }
)


def make_slug(text: str) -> str:
    """Return a slug for `text`, or "" if nothing usable remains (caller falls back)."""
    slug = slugify(text.translate(_REPLACEMENTS)).replace("_", "-")
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    if len(slug) > MAX_SLUG_LENGTH:
        cut = slug[:MAX_SLUG_LENGTH]
        slug = cut.rsplit("-", 1)[0] if "-" in cut else cut
    return slug


def is_valid_slug(value: str) -> bool:
    return len(value) <= MAX_SLUG_LENGTH and bool(SLUG_RE.match(value))

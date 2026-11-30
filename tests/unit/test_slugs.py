from __future__ import annotations

import pytest

from blog.slugs import MAX_SLUG_LENGTH, is_valid_slug, make_slug


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Hà Nội", "ha-noi"),
        ("Đà Lạt mùa đông", "da-lat-mua-dong"),
        ("Café & Crème", "cafe-creme"),
        ("Straße ÆØ", "strasse-aeo"),
        ("  Hello   World  ", "hello-world"),
        ("snake_case__title", "snake-case-title"),
        ("日本の旅", ""),
        ("!!!", ""),
    ],
)
def test_make_slug(text: str, expected: str) -> None:
    assert make_slug(text) == expected


def test_long_slug_cut_at_hyphen() -> None:
    slug = make_slug("word " * 40)
    assert len(slug) <= MAX_SLUG_LENGTH
    assert not slug.endswith("-")
    assert slug.startswith("word-word")


@pytest.mark.parametrize(
    ("value", "ok"),
    [("a", True), ("a-b-1", True), ("A", False), ("a--b", False), ("-a", False), ("a_b", False), ("a" * 81, False)],
)
def test_is_valid_slug(value: str, ok: bool) -> None:
    assert is_valid_slug(value) is ok

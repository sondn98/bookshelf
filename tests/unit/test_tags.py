from __future__ import annotations

import pytest

from blog.posts import TagError, parse_tags


def test_parse_tags_rules() -> None:
    assert parse_tags(" Python ,  django,,  Web   Dev , python ") == ["Python", "django", "Web Dev"]
    assert parse_tags(["a", " b ", "A"]) == ["a", "b"]
    assert parse_tags("") == []


def test_parse_tags_limits() -> None:
    with pytest.raises(TagError, match="At most 10"):
        parse_tags(",".join(f"t{i}" for i in range(11)))
    with pytest.raises(TagError, match="50 characters"):
        parse_tags("x" * 51)
    with pytest.raises(TagError, match="letter or digit"):
        parse_tags("日本")

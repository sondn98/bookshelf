"""Shared pytest fixtures. Settings come from tests/settings.py (see pyproject)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from tests.settings import TEST_ADMIN_PASSWORD, TEST_ADMIN_USERNAME

__all__ = ["TEST_ADMIN_PASSWORD", "TEST_ADMIN_USERNAME"]


@pytest.fixture(autouse=True)
def _media_root(settings: Any, tmp_path: Any) -> None:
    media = tmp_path / "media"
    media.mkdir()
    settings.MEDIA_ROOT = media


@pytest.fixture
def admin_client(client: Any, db: None) -> Any:
    response = client.post("/admin/login/", {"username": TEST_ADMIN_USERNAME, "password": TEST_ADMIN_PASSWORD})
    assert response.status_code == 302, response.content
    return client


@pytest.fixture
def make_post(db: None) -> Callable[..., Any]:
    from blog import posts
    from blog.models import Section

    def _make(title: str = "Hello", *, publish: bool = True, section: Any = None, **kw: Any) -> Any:
        data = posts.PostData(
            title=title,
            slug=kw.pop("slug", ""),
            section=section or Section.uncategorized(),
            summary=kw.pop("summary", ""),
            tags=kw.pop("tags", []),
            body=kw.pop("body", "<p>Body</p>"),
            cover=kw.pop("cover", None),
        )
        return posts.save_post(None, data, publish_now=publish)

    return _make


@pytest.fixture
def make_section(db: None) -> Callable[..., Any]:
    from blog.models import Section

    counter = {"n": 0}

    def _make(name: str, **kw: Any) -> Any:
        from blog.slugs import make_slug

        counter["n"] += 1
        return Section.objects.create(name=name, slug=kw.get("slug", make_slug(name)), position=counter["n"])

    return _make

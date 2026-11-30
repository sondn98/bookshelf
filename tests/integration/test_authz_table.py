"""FR-15: every admin route is default-deny. New routes are covered automatically."""

from __future__ import annotations

import re
from typing import Any

import pytest
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver

pytestmark = pytest.mark.django_db

PUBLIC_ADMIN = {"/admin/login/"}


def _walk(patterns: list[Any], prefix: str = "") -> list[str]:
    urls: list[str] = []
    for p in patterns:
        route = prefix + str(p.pattern)
        if isinstance(p, URLResolver):
            urls.extend(_walk(p.url_patterns, route))
        elif isinstance(p, URLPattern):
            url = "/" + re.sub(r"<(?:\w+:)?\w+>", lambda m: "1" if "int:" in m.group(0) else "x", route)
            urls.append(url.replace("^", "").replace("$", ""))
    return urls


def all_route_urls() -> list[str]:
    return _walk(get_resolver().url_patterns)


def admin_route_urls() -> list[str]:
    return sorted(u for u in all_route_urls() if u.startswith("/admin/") and u not in PUBLIC_ADMIN)


def public_route_urls() -> list[str]:
    return sorted(u for u in all_route_urls() if not u.startswith("/admin/"))


def test_route_table_is_not_empty() -> None:
    urls = admin_route_urls()
    assert "/admin/" in urls and "/admin/posts/new/" in urls and "/admin/media/" in urls
    assert len(urls) >= 14


@pytest.mark.parametrize("url", admin_route_urls())
def test_every_admin_route_denies_anonymous_get(client: Client, url: str) -> None:
    response = client.get(url)
    assert response.status_code == 302, url
    assert response["Location"].startswith("/admin/login/?next=")


@pytest.mark.parametrize("url", admin_route_urls())
def test_every_admin_route_denies_anonymous_post(client: Client, url: str) -> None:
    response = client.post(url, {"title": "x", "name": "x", "direction": "up"})
    assert response.status_code == 403, url


@pytest.mark.parametrize("url", public_route_urls())
def test_public_routes_reject_mutations(client: Client, url: str) -> None:
    response = client.post(url, {})
    assert response.status_code in (403, 404, 405), url

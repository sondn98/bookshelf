from __future__ import annotations

from typing import Any

import pytest

pytestmark = pytest.mark.django_db


def test_security_headers_on_pages(client: Any) -> None:
    response = client.get("/")
    csp = response["Content-Security-Policy"]
    for directive in (
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' https:",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ):
        assert directive in csp
    assert "unsafe-inline" not in csp
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["X-Frame-Options"] == "DENY"
    assert response["Referrer-Policy"] == "same-origin"
    assert response["Cross-Origin-Opener-Policy"] == "same-origin"


def test_hsts_when_secure(client: Any) -> None:
    response = client.get("/", secure=True)
    assert response["Strict-Transport-Security"].startswith("max-age=31536000")


def test_guests_get_no_cookies(client: Any, make_post: Any) -> None:
    post = make_post("Hi", tags=["T"])
    for url in (
        "/",
        f"/posts/{post.slug}/",
        "/sections/uncategorized/",
        "/tags/t/",
        "/search/?q=hi",
        "/feed.xml",
        "/sitemap.xml",
    ):
        response = client.get(url)
        assert response.status_code == 200, url
        assert not response.cookies, (url, response.cookies)


def test_login_page_uses_session_csrf_no_csrftoken_cookie(client: Any) -> None:
    response = client.get("/admin/login/")
    assert "csrftoken" not in response.cookies


def test_no_inline_scripts_in_pages(client: Any, admin_client: Any, make_post: Any) -> None:
    import re

    post = make_post("Hi")
    for c, url in ((client, "/"), (client, f"/posts/{post.slug}/"), (admin_client, "/admin/posts/new/")):
        html = c.get(url).content.decode()
        for tag in re.findall(r"<script[^>]*>", html):
            assert "src=" in tag, (url, tag)
        assert not re.search(r"\son[a-z]+=", html), url
        assert "style=" not in html, url

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from blog.models import Post

pytestmark = pytest.mark.django_db

ATOM = "{http://www.w3.org/2005/Atom}"
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def test_atom_feed_valid_20_latest_no_drafts(client: Any, make_post: Any) -> None:
    for i in range(22):
        post = make_post(f"Post {i}", summary=f"Summary {i}")
        Post.objects.filter(id=post.id).update(published_at=timezone.now() - timedelta(hours=i))
    make_post("Draft only", publish=False)
    response = client.get("/feed.xml")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/atom+xml")
    root = ET.fromstring(response.content)
    entries = root.findall(f"{ATOM}entry")
    assert len(entries) == 20
    titles = [e.findtext(f"{ATOM}title") for e in entries]
    assert titles[0] == "Post 0" and "Draft only" not in titles
    first = entries[0]
    assert first.findtext(f"{ATOM}summary") == "Summary 0"
    assert first.find(f"{ATOM}link").get("href").startswith("http://testserver/posts/")  # type: ignore[union-attr]
    assert first.findtext(f"{ATOM}published") and first.findtext(f"{ATOM}updated")


def test_sitemap_contents(client: Any, make_post: Any, make_section: Any) -> None:
    tech = make_section("Tech")
    pub = make_post("Public", section=tech, tags=["Shown"])
    draft = make_post("Hidden", publish=False, tags=["Secret"])
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    locs = {e.text for e in ET.fromstring(response.content).iter(f"{SM}loc")}
    assert "http://testserver/" in locs
    assert "http://testserver/sections/tech/" in locs
    assert "http://testserver/sections/uncategorized/" in locs
    assert f"http://testserver/posts/{pub.slug}/" in locs
    assert "http://testserver/tags/shown/" in locs
    assert f"http://testserver/posts/{draft.slug}/" not in locs
    assert "http://testserver/tags/secret/" not in locs
    assert not any("/admin" in (loc or "") for loc in locs)


def test_robots_txt(client: Any, db: None) -> None:
    response = client.get("/robots.txt")
    assert response.status_code == 200
    body = response.content.decode()
    assert "Disallow: /admin/" in body
    assert "Sitemap: http://testserver/sitemap.xml" in body

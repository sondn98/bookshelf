from __future__ import annotations

import re
from typing import Any

import pytest

from blog.models import Post, Section

pytestmark = pytest.mark.django_db


def _nav(client: Any) -> list[str]:
    html = client.get("/").content.decode()
    nav = html.split('aria-label="Sections"', 1)[1].split("</nav>", 1)[0]
    return list(re.findall(r'<a href="/sections/[^"]+/"[^>]*>([^<]+)</a>', nav))


def test_create_section(admin_client: Any) -> None:
    response = admin_client.post("/admin/sections/new/", {"name": "Tech", "slug": "", "description": "Bits"})
    assert response.status_code == 302
    section = Section.objects.get(name="Tech")
    assert section.slug == "tech" and section.description == "Bits"
    assert section.position > Section.uncategorized().position


def test_create_duplicate_rejected(admin_client: Any, make_section: Any) -> None:
    make_section("Tech")
    response = admin_client.post("/admin/sections/new/", {"name": "tech", "slug": ""})
    assert response.status_code == 200
    assert "already exists" in response.content.decode()
    response = admin_client.post("/admin/sections/new/", {"name": "Other", "slug": "Bad Slug"})
    assert response.status_code == 200 and Section.objects.count() == 2


def test_rename_changes_slug_old_404_posts_unaffected(
    admin_client: Any, client: Any, make_section: Any, make_post: Any
) -> None:
    tech = make_section("Tech")
    post = make_post("A post", section=tech)
    response = admin_client.post(
        f"/admin/sections/{tech.id}/edit/", {"name": "Technology", "slug": "technology", "description": ""}
    )
    assert response.status_code == 302
    assert client.get("/sections/technology/").status_code == 200
    assert client.get("/sections/tech/").status_code == 404
    assert client.get(f"/posts/{post.slug}/").status_code == 200


def test_move_up_down(admin_client: Any, make_section: Any) -> None:
    a, b = make_section("Alpha"), make_section("Beta")

    def order() -> list[str]:
        return list(Section.objects.order_by("position").values_list("name", flat=True))

    assert order() == ["Uncategorized", "Alpha", "Beta"]
    admin_client.post(f"/admin/sections/{b.id}/move/", {"direction": "up"})
    assert order() == ["Uncategorized", "Beta", "Alpha"]
    admin_client.post(f"/admin/sections/{Section.uncategorized().id}/move/", {"direction": "down"})
    assert order() == ["Beta", "Uncategorized", "Alpha"]
    assert admin_client.post(f"/admin/sections/{a.id}/move/", {"direction": "sideways"}).status_code == 400


def test_confirm_shows_count(admin_client: Any, make_section: Any, make_post: Any) -> None:
    tech = make_section("Tech")
    make_post("One", section=tech)
    make_post("Two", section=tech, publish=False)
    html = admin_client.get(f"/admin/sections/{tech.id}/delete/").content.decode()
    assert "2 posts will be moved to Uncategorized" in html


def test_delete_moves_posts_to_uncategorized(admin_client: Any, client: Any, make_section: Any, make_post: Any) -> None:
    tech = make_section("Tech")
    pub, draft = make_post("One", section=tech), make_post("Two", section=tech, publish=False)
    assert admin_client.post(f"/admin/sections/{tech.id}/delete/").status_code == 302
    assert not Section.objects.filter(id=tech.id).exists()
    uncategorized = Section.uncategorized()
    assert Post.objects.get(id=pub.id).section == uncategorized
    assert Post.objects.get(id=draft.id).section == uncategorized
    assert client.get(f"/posts/{pub.slug}/").status_code == 200


def test_system_section_cannot_be_deleted_or_renamed(admin_client: Any) -> None:
    system = Section.uncategorized()
    assert admin_client.get(f"/admin/sections/{system.id}/delete/").status_code == 403
    assert admin_client.post(f"/admin/sections/{system.id}/delete/").status_code == 403
    response = admin_client.post(
        f"/admin/sections/{system.id}/edit/", {"name": "Misc", "slug": "misc", "description": "Leftovers"}
    )
    assert response.status_code == 302
    system.refresh_from_db()
    assert (system.name, system.slug, system.description) == ("Uncategorized", "uncategorized", "Leftovers")


def test_nav_reflects_add_rename_reorder_delete(admin_client: Any, client: Any, make_post: Any) -> None:
    admin_client.post("/admin/sections/new/", {"name": "Tech", "slug": ""})
    admin_client.post("/admin/sections/new/", {"name": "Travel", "slug": ""})
    assert _nav(client) == ["Tech", "Travel"]
    travel = Section.objects.get(name="Travel")
    admin_client.post(f"/admin/sections/{travel.id}/move/", {"direction": "up"})
    assert _nav(client) == ["Travel", "Tech"]
    tech = Section.objects.get(name="Tech")
    admin_client.post(f"/admin/sections/{tech.id}/edit/", {"name": "Technology", "slug": "technology"})
    assert _nav(client) == ["Travel", "Technology"]
    admin_client.post(f"/admin/sections/{travel.id}/delete/")
    assert _nav(client) == ["Technology"]


def test_uncategorized_hidden_when_empty(client: Any, make_post: Any) -> None:
    assert "Uncategorized" not in _nav(client)
    draft = make_post("Draft", publish=False)
    assert "Uncategorized" not in _nav(client)
    from blog import posts

    posts.publish(draft)
    assert "Uncategorized" in _nav(client)

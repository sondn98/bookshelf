from __future__ import annotations

from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from blog import posts
from blog.media import media_path
from blog.models import Media, Post, Section, Tag
from tests.helpers import image_bytes

pytestmark = pytest.mark.django_db


def _form(**overrides: Any) -> dict[str, Any]:
    data = {
        "title": "My post",
        "slug": "",
        "section": Section.uncategorized().id,
        "summary": "",
        "tags": "",
        "body": "<p>Hello</p>",
        "action": "draft",
    }
    data.update(overrides)
    return data


def test_create_draft_defaults(admin_client: Any) -> None:
    response = admin_client.post(
        "/admin/posts/new/", _form(title="Đà Lạt notes", body="<p>x</p><script>bad()</script>")
    )
    assert response.status_code == 302
    post = Post.objects.get()
    assert post.status == "draft" and post.published_at is None
    assert post.slug == "da-lat-notes"
    assert post.section == Section.uncategorized()
    assert post.body_html == "<p>x</p>"
    assert response["Location"] == f"/admin/posts/{post.id}/edit/"


def test_create_and_publish(admin_client: Any) -> None:
    admin_client.post("/admin/posts/new/", _form(action="publish"))
    post = Post.objects.get()
    assert post.is_published and post.published_at is not None


def test_title_without_slug_chars_gets_fallback_slug(admin_client: Any) -> None:
    admin_client.post("/admin/posts/new/", _form(title="日本の旅"))
    post = Post.objects.get()
    assert post.slug == f"post-{post.id}"


def test_slug_clash_form_error(admin_client: Any, make_post: Any) -> None:
    make_post("Taken", slug="taken")
    response = admin_client.post("/admin/posts/new/", _form(title="Other", slug="taken"))
    assert response.status_code == 200
    assert "Another post already uses this slug." in response.content.decode()
    response = admin_client.post("/admin/posts/new/", _form(title="Other", slug="Not A Slug"))
    assert response.status_code == 200 and Post.objects.count() == 1


def test_edit_updates_fields_and_updated_at(admin_client: Any, make_post: Any, make_section: Any) -> None:
    post = make_post("Old")
    before = post.updated_at
    tech = make_section("Tech")
    response = admin_client.post(
        f"/admin/posts/{post.id}/edit/",
        _form(title="New", slug="new-slug", section=tech.id, summary="S", tags="A, b", body="<p>New body</p>"),
    )
    assert response.status_code == 302
    post.refresh_from_db()
    assert (post.title, post.slug, post.section, post.summary, post.body_html) == (
        "New",
        "new-slug",
        tech,
        "S",
        "<p>New body</p>",
    )
    assert sorted(post.tags.values_list("name", flat=True)) == ["A", "b"]
    assert post.updated_at > before
    assert post.is_published  # editing doesn't change status


def test_publish_sets_published_at_once(admin_client: Any, make_post: Any) -> None:
    post = make_post("Draft", publish=False)
    admin_client.post(f"/admin/posts/{post.id}/publish/")
    post.refresh_from_db()
    first = post.published_at
    assert post.is_published and first is not None
    admin_client.post(f"/admin/posts/{post.id}/unpublish/")
    admin_client.post(f"/admin/posts/{post.id}/publish/")
    post.refresh_from_db()
    assert post.published_at == first


def test_unpublish_hides_and_keeps_date(admin_client: Any, make_post: Any) -> None:
    post = make_post("Public")
    date = post.published_at
    admin_client.post(f"/admin/posts/{post.id}/unpublish/")
    post.refresh_from_db()
    assert post.status == "draft" and post.published_at == date
    assert Client().get(f"/posts/{post.slug}/").status_code == 404  # a guest


def test_delete_removes_post_tags_and_unshared_media(
    admin_client: Any, make_post: Any, django_capture_on_commit_callbacks: Any
) -> None:
    upload = admin_client.post("/admin/media/", {"file": SimpleUploadedFile("a.jpg", image_bytes())})
    shared_url = upload.json()["url"]
    upload2 = admin_client.post("/admin/media/", {"file": SimpleUploadedFile("b.png", image_bytes("PNG"))})
    own_url = upload2.json()["url"]
    body = f'<p><img src="{shared_url}" alt="s"><img src="{own_url}" alt="o"></p>'
    doomed = make_post("Doomed", body=body, tags=["OnlyHere", "Shared"])
    make_post("Keeper", body=f'<p><img src="{shared_url}" alt="s"></p>', tags=["Shared"])
    shared_name, own_name = shared_url.rsplit("/", 1)[1], own_url.rsplit("/", 1)[1]
    assert media_path(own_name).exists()

    assert admin_client.get(f"/admin/posts/{doomed.id}/delete/").status_code == 200
    with django_capture_on_commit_callbacks(execute=True):
        response = admin_client.post(f"/admin/posts/{doomed.id}/delete/")
    assert response.status_code == 302
    assert not Post.objects.filter(id=doomed.id).exists()
    assert not Tag.objects.filter(name="OnlyHere").exists()
    assert Tag.objects.filter(name="Shared").exists()
    assert Media.objects.filter(file_name=shared_name).exists() and media_path(shared_name).exists()
    assert not Media.objects.filter(file_name=own_name).exists()
    assert not media_path(own_name).exists()


def test_admin_list_shows_all_statuses(admin_client: Any, make_post: Any) -> None:
    make_post("Pub one")
    make_post("Draft one", publish=False)
    html = admin_client.get("/admin/").content.decode()
    assert "Pub one" in html and "Draft one" in html
    drafts = admin_client.get("/admin/?status=draft").content.decode()
    assert "Draft one" in drafts and "Pub one" not in drafts


def test_admin_can_preview_draft(admin_client: Any, make_post: Any) -> None:
    post = make_post("Preview me", publish=False)
    response = admin_client.get(f"/posts/{post.slug}/")
    assert response.status_code == 200
    assert "Draft — only you can see this page." in response.content.decode()


def test_tags_reused_case_insensitive_and_pruned(make_post: Any) -> None:
    first = make_post("One", tags=["Python"])
    make_post("Two", tags=["python", "Django"])
    assert Tag.objects.filter(slug="python").count() == 1
    posts.delete_post(Post.objects.get(title="Two"))
    assert not Tag.objects.filter(slug="django").exists()
    assert Tag.objects.filter(slug="python").exists()
    data = posts.PostData(title="One", slug=first.slug, section=first.section, summary="", tags=[], body="", cover=None)
    posts.save_post(first, data)
    assert not Tag.objects.exists()


def test_cover_upload_and_remove(admin_client: Any, make_post: Any, django_capture_on_commit_callbacks: Any) -> None:
    post = make_post("Covered")
    admin_client.post(
        f"/admin/posts/{post.id}/edit/",
        {**_form(title="Covered", slug=post.slug), "cover": SimpleUploadedFile("c.jpg", image_bytes())},
    )
    post.refresh_from_db()
    assert post.cover is not None
    name = post.cover.file_name
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.post(f"/admin/posts/{post.id}/edit/", _form(title="Covered", slug=post.slug, remove_cover="on"))
    post.refresh_from_db()
    assert post.cover is None
    assert not Media.objects.filter(file_name=name).exists()
    assert not media_path(name).exists()


def test_bad_cover_is_form_error(admin_client: Any) -> None:
    response = admin_client.post("/admin/posts/new/", {**_form(), "cover": SimpleUploadedFile("c.gif", b"GIF89a....")})
    assert response.status_code == 200
    assert "valid JPEG or PNG" in response.content.decode()
    assert not Post.objects.exists()

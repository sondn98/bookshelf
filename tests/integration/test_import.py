from __future__ import annotations

from typing import Any

import pytest
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile

from blog.models import Post, Section

pytestmark = pytest.mark.django_db


def _upload(client: Any, data: bytes, name: str = "post.md") -> Any:
    return client.post("/admin/import/", {"file": SimpleUploadedFile(name, data)})


def test_import_md_creates_draft(admin_client: Any) -> None:
    response = _upload(admin_client, b"---\ntitle: From file\n---\nHello\n")
    post = Post.objects.get()
    assert response.status_code == 302 and response["Location"] == f"/admin/posts/{post.id}/edit/"
    assert post.title == "From file" and post.status == "draft"


def test_slug_clash_suffix(admin_client: Any, make_post: Any) -> None:
    make_post("Taken", slug="same")
    make_post("Taken 2", slug="same-2")
    response = _upload(admin_client, b"---\ntitle: X\nslug: same\n---\nx\n")
    new = Post.objects.order_by("-id").first()
    assert new is not None and new.slug == "same-3"
    messages = [str(m) for m in get_messages(response.wsgi_request)]
    assert any("same-3" in m for m in messages)


def test_unknown_section_falls_back_with_warning(admin_client: Any) -> None:
    response = _upload(admin_client, b"---\ntitle: X\nsection: Nope\n---\nx\n")
    post = Post.objects.get()
    assert post.section == Section.uncategorized()
    assert not Section.objects.filter(name="Nope").exists()
    messages = [str(m) for m in get_messages(response.wsgi_request)]
    assert any("Nope" in m and "Uncategorized" in m for m in messages)


def test_rejected_import_creates_nothing(admin_client: Any) -> None:
    response = _upload(admin_client, b"---\ntitle: [bad\n---\nx\n")
    assert response.status_code == 200
    assert "not valid YAML" in response.content.decode()
    assert not Post.objects.exists()
    assert "Choose a .md" in admin_client.post("/admin/import/", {}).content.decode()

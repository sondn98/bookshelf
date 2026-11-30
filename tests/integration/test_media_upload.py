from __future__ import annotations

from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from blog.models import Media
from tests.helpers import image_bytes

pytestmark = pytest.mark.django_db


def test_upload_201_json(admin_client: Any) -> None:
    response = admin_client.post(
        "/admin/media/", {"file": SimpleUploadedFile("photo.jpeg", image_bytes(size=(40, 30)))}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["url"].startswith("/media/") and body["url"].endswith(".jpg")
    assert (body["width"], body["height"]) == (40, 30)
    assert Media.objects.count() == 1


def test_upload_400_json(admin_client: Any) -> None:
    bad = admin_client.post("/admin/media/", {"file": SimpleUploadedFile("x.png", b"not an image")})
    assert bad.status_code == 400
    assert "error" in bad.json()
    missing = admin_client.post("/admin/media/", {})
    assert missing.status_code == 400
    assert Media.objects.count() == 0

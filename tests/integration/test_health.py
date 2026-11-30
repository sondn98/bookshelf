from __future__ import annotations

from typing import Any

import pytest

pytestmark = pytest.mark.django_db


def test_healthz_ok(client: Any) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.content == b"ok"


def test_healthz_503_when_media_unwritable(client: Any, settings: Any, tmp_path: Any) -> None:
    settings.MEDIA_ROOT = tmp_path / "does-not-exist"
    response = client.get("/healthz")
    assert response.status_code == 503
    assert response.content == b"unavailable"


def test_healthz_503_when_db_unavailable(client: Any, monkeypatch: Any) -> None:
    from blog import views_public

    class Broken:
        def cursor(self) -> Any:
            raise RuntimeError("db down")

    monkeypatch.setattr(views_public, "connection", Broken())
    response = client.get("/healthz")
    assert response.status_code == 503
    assert b"db down" not in response.content

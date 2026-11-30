from __future__ import annotations

import dataclasses
from datetime import timedelta
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from blog import auth
from blog.models import LoginAttempt
from tests.conftest import TEST_ADMIN_PASSWORD, TEST_ADMIN_USERNAME

pytestmark = pytest.mark.django_db

GOOD = {"username": TEST_ADMIN_USERNAME, "password": TEST_ADMIN_PASSWORD}


def _login(client: Client, **overrides: str) -> Any:
    return client.post("/admin/login/", {**GOOD, **overrides}, REMOTE_ADDR=overrides.pop("ip", "10.0.0.1"))


def test_login_success(client: Client) -> None:
    response = _login(client)
    assert response.status_code == 302 and response["Location"] == "/admin/"
    assert client.get("/admin/").status_code == 200


def test_login_redirects_to_safe_next_only(client: Client) -> None:
    ok = client.post("/admin/login/", {**GOOD, "next": "/admin/sections/"})
    assert ok["Location"] == "/admin/sections/"
    client.post("/admin/logout/")
    evil = client.post("/admin/login/", {**GOOD, "next": "https://evil.example/"})
    assert evil["Location"] == "/admin/"


def test_login_wrong_password(client: Client) -> None:
    response = _login(client, password="wrong password!!")
    assert response.status_code == 200
    assert "Invalid username or password." in response.content.decode()
    assert client.get("/admin/").status_code == 302


def test_login_unknown_user_same_message(client: Client) -> None:
    wrong_pw = _login(client, password="wrong password!!").content.decode()
    unknown = _login(client, username="nobody").content.decode()
    assert "Invalid username or password." in wrong_pw
    assert "Invalid username or password." in unknown


def test_rate_limit_429_after_5_failures_even_with_correct_password(client: Client) -> None:
    for _ in range(5):
        assert _login(client, password="wrong password!!").status_code == 200
    locked = client.post("/admin/login/", GOOD, REMOTE_ADDR="10.0.0.1")
    assert locked.status_code == 429
    assert client.get("/admin/").status_code == 302
    # A different IP is unaffected.
    assert client.post("/admin/login/", GOOD, REMOTE_ADDR="10.0.0.2").status_code == 302


def test_rate_limit_window_expires(client: Client) -> None:
    for _ in range(5):
        _login(client, password="wrong password!!")
    LoginAttempt.objects.update(attempted_at=timezone.now() - timedelta(minutes=16))
    assert client.post("/admin/login/", GOOD, REMOTE_ADDR="10.0.0.1").status_code == 302


def test_successful_login_clears_failures(client: Client) -> None:
    for _ in range(4):
        _login(client, password="wrong password!!")
    assert client.post("/admin/login/", GOOD, REMOTE_ADDR="10.0.0.1").status_code == 302
    assert LoginAttempt.objects.count() == 0


def test_rate_limit_uses_forwarded_ip_only_when_trusted(client: Client, settings: Any) -> None:
    settings.BOOKSHELF_TRUST_PROXY = False
    for i in range(5):
        client.post(
            "/admin/login/",
            {**GOOD, "password": "wrong password!!"},
            REMOTE_ADDR="10.0.0.9",
            HTTP_X_FORWARDED_FOR=f"1.2.3.{i}",
        )
    assert set(LoginAttempt.objects.values_list("ip", flat=True)) == {"10.0.0.9"}

    LoginAttempt.objects.all().delete()
    settings.BOOKSHELF_TRUST_PROXY = True
    client.post(
        "/admin/login/",
        {**GOOD, "password": "wrong password!!"},
        REMOTE_ADDR="172.18.0.2",
        HTTP_X_FORWARDED_FOR="spoofed, 203.0.113.7",
    )
    assert list(LoginAttempt.objects.values_list("ip", flat=True)) == ["203.0.113.7"]


def test_session_cookie_attributes_and_sliding_expiry(client: Client, settings: Any) -> None:
    response = _login(client)
    cookie = response.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    assert int(cookie["max-age"]) == 7 * 24 * 3600
    again = client.get("/admin/")
    assert settings.SESSION_COOKIE_NAME in again.cookies  # re-issued on each request (sliding)


def test_session_expired_requires_login(client: Client) -> None:
    from django.contrib.sessions.models import Session

    _login(client)
    Session.objects.update(expire_date=timezone.now() - timedelta(seconds=1))
    assert client.get("/admin/").status_code == 302


def test_session_id_rotated_on_login(client: Client, settings: Any) -> None:
    client.get("/admin/login/")
    before = client.cookies.get(settings.SESSION_COOKIE_NAME)
    _login(client)
    after = client.cookies[settings.SESSION_COOKIE_NAME].value
    assert before is None or before.value != after


def test_logout_invalidates_session(client: Client, settings: Any) -> None:
    _login(client)
    old_key = client.cookies[settings.SESSION_COOKIE_NAME].value
    assert client.post("/admin/logout/").status_code == 302
    stale = Client()
    stale.cookies[settings.SESSION_COOKIE_NAME] = old_key
    assert stale.get("/admin/").status_code == 302


def test_logout_requires_post(client: Client) -> None:
    _login(client)
    assert client.get("/admin/logout/").status_code == 405
    assert client.get("/admin/").status_code == 200


def test_credential_change_invalidates_sessions(client: Client, settings: Any, monkeypatch: Any) -> None:
    _login(client)
    assert client.get("/admin/").status_code == 200
    settings.CONFIG = dataclasses.replace(settings.CONFIG, admin_password="a brand new password")
    monkeypatch.setattr(auth, "_password_hash", None)
    assert client.get("/admin/").status_code == 302


def test_csrf_rejected_on_every_admin_post(db: None) -> None:
    from tests.integration.test_authz_table import admin_route_urls

    csrf_client = Client(enforce_csrf_checks=True)
    login = csrf_client.post("/admin/login/", GOOD)
    assert login.status_code == 403  # no token

    # Log in properly (fetch token from the form), then try every POST without a token.
    page = csrf_client.get("/admin/login/")
    token = page.context["csrf_token"]
    assert csrf_client.post("/admin/login/", {**GOOD, "csrfmiddlewaretoken": str(token)}).status_code == 302
    for url in admin_route_urls():
        response = csrf_client.post(url, {})
        assert response.status_code == 403, url

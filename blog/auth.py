"""THE authentication seam (HLD §6, LLD §5).

This is the only module that knows how the Admin is identified. A future OIDC
callback would verify the provider response and then call `login()`.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.http import HttpRequest
from django.utils import timezone

from blog.models import LoginAttempt
from blog.netutil import client_ip

logger = logging.getLogger(__name__)

ADMIN_IDENTITY = "admin"
IDENTITY_KEY = "identity"
FINGERPRINT_KEY = "cred_fp"
MAX_FAILURES = 5
FAILURE_WINDOW = timedelta(minutes=15)

_password_hash: str | None = None


class LoginLocked(Exception):
    """Too many failed attempts from this IP inside the window (FR-12)."""


def _admin_password_hash() -> str:
    global _password_hash
    if _password_hash is None:
        _password_hash = make_password(settings.CONFIG.admin_password)
    return _password_hash


def _fingerprint() -> str:
    cfg = settings.CONFIG
    message = f"{cfg.admin_username}\0{cfg.admin_password}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def check_password_login(request: HttpRequest, username: str, password: str) -> bool:
    """Verify env credentials with per-IP rate limiting. Raises LoginLocked."""
    ip = client_ip(request) or "0.0.0.0"  # noqa: S104 - placeholder for an unknown peer, not a bind address
    now = timezone.now()
    LoginAttempt.objects.filter(attempted_at__lt=now - FAILURE_WINDOW).delete()
    if LoginAttempt.objects.filter(ip=ip).count() >= MAX_FAILURES:
        logger.warning("login locked", extra={"ip": ip})
        raise LoginLocked

    # Always run the (slow) hash check so unknown usernames take the same time.
    password_ok = check_password(password, _admin_password_hash())
    username_ok = hmac.compare_digest(username.encode(), settings.CONFIG.admin_username.encode())
    if password_ok and username_ok:
        LoginAttempt.objects.filter(ip=ip).delete()
        return True

    LoginAttempt.objects.create(ip=ip)
    logger.warning("login failed", extra={"ip": ip})  # username deliberately not logged
    return False


def login(request: HttpRequest) -> None:
    request.session.cycle_key()
    request.session[IDENTITY_KEY] = ADMIN_IDENTITY
    request.session[FINGERPRINT_KEY] = _fingerprint()
    logger.info("login succeeded", extra={"ip": client_ip(request)})


def logout(request: HttpRequest) -> None:
    request.session.flush()
    logger.info("logout", extra={"ip": client_ip(request)})


def is_admin(request: HttpRequest) -> bool:
    session = getattr(request, "session", None)
    if session is None or session.get(IDENTITY_KEY) != ADMIN_IDENTITY:
        return False
    stored = session.get(FINGERPRINT_KEY, "")
    return isinstance(stored, str) and hmac.compare_digest(stored, _fingerprint())

"""Request logging and the default-deny admin guard (LLD §4, §11.3)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect

from blog import auth
from blog.netutil import client_ip

ADMIN_PREFIX = "/admin/"
LOGIN_PATH = "/admin/login/"
PUBLIC_ADMIN_PATHS = frozenset({LOGIN_PATH})

request_logger = logging.getLogger("bookshelf.request")


class RequestLogMiddleware:
    """One INFO line per request. The query string is deliberately omitted."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        start = time.monotonic()
        response = self.get_response(request)
        request_logger.info(
            "request",
            extra={
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": round((time.monotonic() - start) * 1000, 1),
                "ip": client_ip(request),
            },
        )
        return response


class AdminGuardMiddleware:
    """Default-deny for every path under /admin/ except PUBLIC_ADMIN_PATHS (FR-15).

    Views never perform their own role checks.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        path = request.path
        if path.startswith(ADMIN_PREFIX) and path not in PUBLIC_ADMIN_PATHS and not auth.is_admin(request):
            if request.method in ("GET", "HEAD"):
                return HttpResponseRedirect(f"{LOGIN_PATH}?{urlencode({'next': path})}")
            raise PermissionDenied
        return self.get_response(request)

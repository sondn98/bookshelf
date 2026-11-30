"""Typed configuration loaded from environment variables (LLD §10).

All problems are collected and reported together; values are never echoed.
"""

from __future__ import annotations

import zoneinfo
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

PLACEHOLDER_PREFIX = "change-me"
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


class ConfigError(Exception):
    """Raised when required configuration is missing or invalid."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("Invalid configuration:\n  - " + "\n  - ".join(problems))


@dataclass(frozen=True)
class Config:
    secret_key: str
    debug: bool
    site_url: str
    admin_username: str
    admin_password: str
    data_dir: Path
    media_dir: Path
    site_title: str
    site_description: str
    time_zone: str
    trust_proxy: bool
    cookie_secure: bool
    log_level: str

    @property
    def site_host(self) -> str:
        return urlsplit(self.site_url).hostname or "localhost"

    @property
    def site_origin(self) -> str:
        parts = urlsplit(self.site_url)
        return f"{parts.scheme}://{parts.netloc}"


def _parse_bool(name: str, raw: str | None, default: bool, problems: list[str]) -> bool:
    if raw is None or raw == "":
        return default
    value = raw.strip().lower()
    if value in ("1", "true", "yes", "on"):
        return True
    if value in ("0", "false", "no", "off"):
        return False
    problems.append(f"{name} must be a boolean (true/false)")
    return default


def _is_placeholder(value: str) -> bool:
    return value.strip().lower().startswith(PLACEHOLDER_PREFIX)


def load_config(env: Mapping[str, str]) -> Config:
    problems: list[str] = []

    debug = _parse_bool("DJANGO_DEBUG", env.get("DJANGO_DEBUG"), False, problems)

    secret_key = env.get("DJANGO_SECRET_KEY", "")
    if not secret_key:
        problems.append("DJANGO_SECRET_KEY is required")
    elif len(secret_key) < 50 or _is_placeholder(secret_key):
        problems.append("DJANGO_SECRET_KEY must be at least 50 characters and not a placeholder")

    site_url = env.get("BOOKSHELF_SITE_URL", "")
    if not site_url:
        if debug:
            site_url = "http://localhost:8000"
        else:
            problems.append("BOOKSHELF_SITE_URL is required when DJANGO_DEBUG is false")
    if site_url:
        parts = urlsplit(site_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            problems.append("BOOKSHELF_SITE_URL must be an absolute http(s) URL")

    admin_username = env.get("ADMIN_USERNAME", "")
    if not admin_username:
        problems.append("ADMIN_USERNAME is required")
    elif len(admin_username) > 150:
        problems.append("ADMIN_USERNAME must be at most 150 characters")

    admin_password = env.get("ADMIN_PASSWORD", "")
    if not admin_password:
        problems.append("ADMIN_PASSWORD is required")
    elif len(admin_password) < 12 or _is_placeholder(admin_password):
        problems.append("ADMIN_PASSWORD must be at least 12 characters and not a placeholder")

    data_dir = Path(env.get("BOOKSHELF_DATA_DIR") or "./var").resolve()
    media_dir = Path(env.get("BOOKSHELF_MEDIA_DIR") or str(data_dir / "media")).resolve()

    time_zone = env.get("BOOKSHELF_TIME_ZONE") or "UTC"
    if time_zone not in zoneinfo.available_timezones():
        problems.append("BOOKSHELF_TIME_ZONE must be a valid IANA time zone")

    trust_proxy = _parse_bool("BOOKSHELF_TRUST_PROXY", env.get("BOOKSHELF_TRUST_PROXY"), False, problems)
    cookie_secure = _parse_bool("BOOKSHELF_COOKIE_SECURE", env.get("BOOKSHELF_COOKIE_SECURE"), not debug, problems)

    log_level = (env.get("BOOKSHELF_LOG_LEVEL") or "INFO").upper()
    if log_level not in LOG_LEVELS:
        problems.append(f"BOOKSHELF_LOG_LEVEL must be one of {', '.join(LOG_LEVELS)}")

    if problems:
        raise ConfigError(problems)

    return Config(
        secret_key=secret_key,
        debug=debug,
        site_url=site_url.rstrip("/"),
        admin_username=admin_username,
        admin_password=admin_password,
        data_dir=data_dir,
        media_dir=media_dir,
        site_title=env.get("BOOKSHELF_SITE_TITLE") or "Bookshelf",
        site_description=env.get("BOOKSHELF_SITE_DESCRIPTION")
        or "Notes and stories on what I've learned along the way",
        time_zone=time_zone,
        trust_proxy=trust_proxy,
        cookie_secure=cookie_secure,
        log_level=log_level,
    )

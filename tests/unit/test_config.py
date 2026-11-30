from __future__ import annotations

import pytest

from bookshelf.config import ConfigError, load_config

GOOD = {
    "DJANGO_SECRET_KEY": "s" * 60,
    "BOOKSHELF_SITE_URL": "https://blog.example.com/",
    "ADMIN_USERNAME": "owner",
    "ADMIN_PASSWORD": "a-long-enough-password",
}


def test_valid_config_loads_with_defaults() -> None:
    cfg = load_config(GOOD)
    assert cfg.site_url == "https://blog.example.com"
    assert cfg.site_host == "blog.example.com"
    assert cfg.site_origin == "https://blog.example.com"
    assert cfg.debug is False
    assert cfg.cookie_secure is True
    assert cfg.time_zone == "UTC"
    assert cfg.site_title == "Bookshelf"


def test_missing_required_values_are_all_reported_together() -> None:
    with pytest.raises(ConfigError) as exc:
        load_config({})
    joined = "\n".join(exc.value.problems)
    for name in ("DJANGO_SECRET_KEY", "BOOKSHELF_SITE_URL", "ADMIN_USERNAME", "ADMIN_PASSWORD"):
        assert name in joined
    assert len(exc.value.problems) == 4


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("DJANGO_SECRET_KEY", "short"),
        ("DJANGO_SECRET_KEY", "change-me" + "x" * 60),
        ("ADMIN_PASSWORD", "short"),
        ("ADMIN_PASSWORD", "change-me-please-now"),
        ("BOOKSHELF_SITE_URL", "blog.example.com"),
        ("BOOKSHELF_TIME_ZONE", "Mars/Olympus"),
        ("BOOKSHELF_TRUST_PROXY", "maybe"),
        ("BOOKSHELF_LOG_LEVEL", "LOUD"),
    ],
)
def test_invalid_values_rejected_without_echoing_value(key: str, value: str) -> None:
    with pytest.raises(ConfigError) as exc:
        load_config({**GOOD, key: value})
    assert key in str(exc.value)
    assert value not in str(exc.value)


def test_debug_defaults_site_url_and_insecure_cookie() -> None:
    env = {k: v for k, v in GOOD.items() if k != "BOOKSHELF_SITE_URL"}
    cfg = load_config({**env, "DJANGO_DEBUG": "true"})
    assert cfg.site_url == "http://localhost:8000"
    assert cfg.cookie_secure is False

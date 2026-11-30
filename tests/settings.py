"""Test settings: set a known environment, then load the real settings module."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="bookshelf-test-")

TEST_ADMIN_USERNAME = "admin"
TEST_ADMIN_PASSWORD = "correct horse battery staple"

os.environ.update(
    {
        "DJANGO_SECRET_KEY": "test-secret-key-" + "x" * 50,
        "DJANGO_DEBUG": "false",
        "BOOKSHELF_SITE_URL": "http://testserver",
        "ADMIN_USERNAME": TEST_ADMIN_USERNAME,
        "ADMIN_PASSWORD": TEST_ADMIN_PASSWORD,
        "BOOKSHELF_DATA_DIR": os.path.join(_TMP, "data"),
        "BOOKSHELF_MEDIA_DIR": os.path.join(_TMP, "media"),
        "BOOKSHELF_COOKIE_SECURE": "false",
        "BOOKSHELF_LOG_LEVEL": "WARNING",
    }
)

from bookshelf.settings import *  # noqa: E402, F403
from bookshelf.settings import STORAGES  # noqa: E402

# Manifest storage needs collectstatic; tests use plain storage.
STORAGES = {**STORAGES, "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
STATIC_ROOT = Path(_TMP) / "static"
STATIC_ROOT.mkdir(exist_ok=True)
PASSWORD_HASHERS = ["django.contrib.auth.hashers.PBKDF2PasswordHasher"]

"""E2E tests against the compose stack (deploy/compose.e2e.yml), see README.

Run: (cd deploy && docker compose --env-file .env.e2e -f docker-compose.yml -f compose.e2e.yml up -d --build)
     uv run pytest tests/e2e
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, BrowserContext, Page

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deploy"
BASE_URL = os.environ.get("E2E_BASE_URL", f"http://localhost:{os.environ.get('E2E_HTTP_PORT', '8080')}")


def _e2e_env() -> dict[str, str]:
    values = {}
    for line in (DEPLOY / ".env.e2e").read_text().splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


ENV = _e2e_env()
ADMIN_USERNAME = ENV["ADMIN_USERNAME"]
ADMIN_PASSWORD = ENV["ADMIN_PASSWORD"]


@pytest.fixture(scope="session")
def base_url() -> str:
    return BASE_URL


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict[str, Any]) -> dict[str, Any]:
    return {**browser_context_args, "base_url": BASE_URL}


@pytest.fixture
def unique() -> str:
    return uuid.uuid4().hex[:8]


def login(page: Page) -> None:
    page.goto("/admin/login/")
    page.get_by_label("Username").fill(ADMIN_USERNAME)
    page.get_by_label("Password").fill(ADMIN_PASSWORD)
    page.get_by_role("button", name="Log in").click()
    page.wait_for_url("**/admin/")


@pytest.fixture
def admin_page(browser: Browser) -> Iterator[Page]:
    context: BrowserContext = browser.new_context(base_url=BASE_URL)
    page = context.new_page()
    login(page)
    yield page
    context.close()


@pytest.fixture
def guest_page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context(base_url=BASE_URL)
    page = context.new_page()
    yield page
    context.close()


def compose(*args: str) -> list[str]:
    return [
        "docker", "compose", "--env-file", ".env.e2e",
        "-f", "docker-compose.yml", "-f", "compose.e2e.yml", *args,
    ]  # fmt: skip

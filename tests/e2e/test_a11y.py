"""E2E: axe-core finds no serious/critical violations on main pages in both themes (NFR-5).

axe is injected as a script, which the site's CSP (rightly) blocks, so these contexts
use bypass_csp=True. That only affects the test browser.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page

from tests.e2e.conftest import BASE_URL, login

AXE = (Path(__file__).parent / "vendor" / "axe.min.js").read_text()
GUEST_PAGES = ["/", "/search/?q=e2e", "/admin/login/"]
ADMIN_PAGES = ["/admin/", "/admin/posts/new/", "/admin/sections/", "/admin/import/"]


@pytest.fixture
def axe_page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context(base_url=BASE_URL, bypass_csp=True)
    yield context.new_page()
    context.close()


def _violations(page: Page) -> list[str]:
    page.add_script_tag(content=AXE)
    results = page.evaluate("async () => (await axe.run(document, {resultTypes: ['violations']})).violations")
    return [
        f"{v['id']} ({v['impact']}): {v['help']} → {[n['target'] for n in v['nodes']][:3]}"
        for v in results
        if v["impact"] in ("serious", "critical")
    ]


def _set_theme(page: Page, theme: str) -> None:
    page.goto("/")
    page.evaluate("t => localStorage.setItem('theme', t)", theme)


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_guest_pages_accessible(axe_page: Page, theme: str) -> None:
    _set_theme(axe_page, theme)
    for path in GUEST_PAGES:
        axe_page.goto(path)
        assert axe_page.locator("html").get_attribute("data-theme") == theme
        assert _violations(axe_page) == [], path


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_post_and_admin_pages_accessible(axe_page: Page, theme: str) -> None:
    _set_theme(axe_page, theme)
    login(axe_page)
    for path in ADMIN_PAGES:
        axe_page.goto(path)
        assert _violations(axe_page) == [], path
    # A published post with a table and a code block, so the post page is always checked.
    axe_page.goto("/admin/posts/new/")
    axe_page.get_by_label("Title").fill(f"A11y {theme} {uuid.uuid4().hex[:6]}")
    axe_page.get_by_label("Summary").fill("Accessibility check")
    axe_page.locator(".ProseMirror").click()
    axe_page.keyboard.type("Paragraph with a ")
    axe_page.get_by_label("Table", exact=True).select_option("insert")
    axe_page.keyboard.type("Header")
    axe_page.get_by_label("Code block language").select_option("python")
    axe_page.locator(".ProseMirror > p").last.click()
    axe_page.get_by_role("button", name="Code block").click()
    axe_page.keyboard.type("def f():\n    return 1")
    axe_page.get_by_role("button", name="Save & publish").click()
    axe_page.get_by_text("Post published.").wait_for()
    preview = axe_page.get_by_role("link", name="Preview ↗").get_attribute("href")
    assert preview
    axe_page.goto(preview)
    assert axe_page.locator(".post-body table").count() == 1
    assert axe_page.locator(".post-body pre.code").count() == 1
    assert _violations(axe_page) == [], axe_page.url

"""E2E: theme switch (FR-10) and mobile layout (NFR-6)."""

from __future__ import annotations

from playwright.sync_api import Browser, Page, expect


def test_theme_toggle_persists(guest_page: Page) -> None:
    page = guest_page
    page.goto("/")
    html = page.locator("html")
    expect(html).to_have_attribute("data-theme", "dark")
    toggle = page.locator("#theme-toggle")
    expect(toggle).to_be_visible()
    toggle.click()
    expect(html).to_have_attribute("data-theme", "light")
    page.goto("/search/")
    expect(html).to_have_attribute("data-theme", "light")
    assert page.context.cookies() == []  # stored in localStorage, not a cookie
    page.locator("#theme-toggle").click()
    expect(html).to_have_attribute("data-theme", "dark")


def test_no_js_is_dark_and_hides_toggle(browser: Browser, base_url: str) -> None:
    context = browser.new_context(base_url=base_url, java_script_enabled=False)
    page = context.new_page()
    page.goto("/")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    expect(page.locator("#theme-toggle")).to_be_hidden()
    context.close()


def test_mobile_360_no_horizontal_scroll(browser: Browser, base_url: str) -> None:
    context = browser.new_context(base_url=base_url, viewport={"width": 360, "height": 740})
    page = context.new_page()
    for path in ("/", "/search/", "/admin/login/"):
        page.goto(path)
        overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, (path, overflow)
    context.close()

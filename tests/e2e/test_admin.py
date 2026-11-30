"""E2E: admin composes (table + code + image), publishes, guest sees it; import (FR-20, FR-27, FR-28)."""

from __future__ import annotations

import re
import urllib.request

from playwright.sync_api import FilePayload, Page, expect

from tests.e2e.helpers import jpeg_bytes


def _create_section(page: Page, name: str) -> None:
    page.goto("/admin/sections/new/")
    page.get_by_label("Name").fill(name)
    page.get_by_role("button", name="Save").click()
    expect(page.get_by_text(f"Section “{name}” created.")).to_be_visible()


def test_compose_table_code_image_publish_guest_sees(admin_page: Page, guest_page: Page, unique: str) -> None:
    page = admin_page
    section = f"Travel {unique}"
    _create_section(page, section)

    page.goto("/admin/posts/new/")
    title = f"Trip report {unique}"
    page.get_by_label("Title").fill(title)
    page.get_by_label("Section").select_option(label=section)
    page.get_by_label("Tags").fill("e2e, travel")
    page.get_by_label("Summary").fill("A short summary")

    editor = page.locator(".ProseMirror")
    editor.click()
    page.keyboard.type("Intro paragraph with text.")
    page.keyboard.press("Enter")

    # Table
    page.get_by_label("Table", exact=True).select_option("insert")
    page.keyboard.type("City")
    page.keyboard.press("Tab")
    page.keyboard.type("Nights")
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    page.keyboard.type("Hanoi")
    page.keyboard.press("Tab")
    page.keyboard.type("3")

    # Code block in the trailing paragraph after the table
    editor.locator(":scope > p").last.click()
    page.get_by_label("Code block language").select_option("python")
    page.get_by_role("button", name="Code block").click()
    page.keyboard.type("def hello():\n    return 1")
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")

    # Image: pick file → required alt text dialog
    page.locator("#editor input[type=file]").set_input_files(
        files=[FilePayload(name="photo.jpg", mimeType="image/jpeg", buffer=jpeg_bytes())]
    )
    dialog = page.locator("#alt-dialog")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Insert").click()
    expect(dialog.locator("#alt-error")).to_be_visible()  # alt text is required
    dialog.get_by_label("Alternative text").fill("A blue photo")
    dialog.get_by_role("button", name="Insert").click()
    expect(editor.locator('img[alt="A blue photo"]')).to_be_visible()

    page.get_by_role("button", name="Save & publish").click()
    expect(page.get_by_text("Post published.")).to_be_visible()

    # Guest: section nav → post
    guest = guest_page
    guest.goto("/")
    guest.get_by_role("navigation", name="Sections").get_by_role("link", name=section).click()
    guest.get_by_role("link", name=title).click()
    expect(guest.get_by_role("heading", level=1)).to_have_text(title)
    body = guest.locator(".post-body")
    expect(body.locator("table td", has_text="Hanoi")).to_be_visible()
    expect(body.locator("table th", has_text="City")).to_be_visible()
    expect(body.locator("pre.code code.language-python span.k", has_text="def")).to_be_visible()
    image = body.locator('img[alt="A blue photo"]')
    expect(image).to_be_visible()
    src = image.get_attribute("src")
    assert src and src.startswith("/media/")
    assert image.evaluate("img => img.naturalWidth") == 1600  # downscaled from 2400

    with urllib.request.urlopen(f"{guest.url.split('/posts/')[0]}{src}") as response:  # noqa: S310
        assert response.headers["Content-Type"] == "image/jpeg"
        assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_import_markdown_post(admin_page: Page, guest_page: Page, unique: str) -> None:
    page = admin_page
    markdown = (
        f"---\ntitle: Imported {unique}\nsection: Nowhere {unique}\nstatus: published\ntags: [imported]\n---\n"
        "Some **bold** text.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n"
    ).encode()
    page.goto("/admin/import/")
    page.get_by_label("File").set_input_files(
        files=[FilePayload(name="post.md", mimeType="text/markdown", buffer=markdown)]
    )
    page.get_by_role("button", name="Import").click()
    expect(page.get_by_text(f"Imported “Imported {unique}” as published.")).to_be_visible()
    expect(page.get_by_text(f"Section “Nowhere {unique}” does not exist")).to_be_visible()

    guest_page.goto("/search/?q=" + unique)
    guest_page.get_by_role("link", name=f"Imported {unique}").click()
    expect(guest_page.locator(".post-body strong")).to_have_text("bold")
    expect(guest_page.locator(".post-body table td").first).to_have_text("1")


def test_guest_cannot_reach_admin(guest_page: Page) -> None:
    guest_page.goto("/admin/posts/new/")
    expect(guest_page).to_have_url(re.compile(r".*/admin/login/\?next=.*"))

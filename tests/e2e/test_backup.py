"""E2E: backup container snapshots DB + media to the local restic repo and restores (FR-35)."""

from __future__ import annotations

import subprocess

from playwright.sync_api import Page

from tests.e2e.conftest import DEPLOY, compose


def _run(*args: str) -> str:
    result = subprocess.run(compose(*args), cwd=DEPLOY, capture_output=True, text=True, timeout=300, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def test_backup_then_restore_roundtrip(admin_page: Page, unique: str) -> None:
    page = admin_page
    title = f"Backed up {unique}"
    page.goto("/admin/posts/new/")
    page.get_by_label("Title").fill(title)
    page.locator(".ProseMirror").click()
    page.keyboard.type("Keep me safe.")
    page.get_by_role("button", name="Save draft").click()
    page.get_by_text("Draft saved.").wait_for()

    out = _run("exec", "-T", "backup", "backup.sh")
    assert "backup:" in out and "done" in out

    restored = _run(
        "run", "--rm", "-T", "--no-deps", "--entrypoint", "sh", "-v", "/restore", "backup", "-c",
        "restore.sh latest >/dev/null && sqlite3 /restore/tmp/snap/db.sqlite3 "
        "\"SELECT title FROM blog_post\" && ls /restore/source/media | head -1",
    )  # fmt: skip
    assert title in restored

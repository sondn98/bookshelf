from __future__ import annotations

import io
import zipfile
from datetime import datetime
from typing import Any

import pytest

from blog import importer
from blog.models import Post, Section
from tests.helpers import image_bytes

pytestmark = pytest.mark.django_db


def _import(data: bytes, name: str = "post.md") -> importer.ImportResult:
    return importer.import_upload(io.BytesIO(data), name, len(data))


def _zip(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buf.getvalue()


def test_front_matter_mapping(make_section: Any) -> None:
    make_section("Tech")
    md = (
        "---\n"
        "title: Imported title\n"
        "slug: my-import\n"
        "section: tech\n"
        "summary: Short summary\n"
        "tags: [Python, Django]\n"
        "date: 2025-03-04\n"
        "status: published\n"
        "---\n"
        "Body **bold**\n"
    )
    result = _import(md.encode())
    post = result.post
    assert (post.title, post.slug, post.section.slug, post.summary) == (
        "Imported title",
        "my-import",
        "tech",
        "Short summary",
    )
    assert sorted(post.tags.values_list("name", flat=True)) == ["Django", "Python"]
    assert post.is_published and post.published_at is not None
    assert post.published_at.date().isoformat() == "2025-03-04"
    assert "<strong>bold</strong>" in post.body_html
    assert result.warnings == []


def test_defaults_without_front_matter() -> None:
    post = _import(b"Just text\n", "my-notes.md").post
    assert post.title == "my-notes"
    assert post.status == "draft" and post.section == Section.uncategorized()
    assert post.slug == "my-notes"


def test_title_from_h1_or_filename() -> None:
    post = _import(b"# The Heading\n\nParagraph\n", "file.md").post
    assert post.title == "The Heading"
    assert "<h1" not in post.body_html and "The Heading" not in post.body_html
    later = _import(b"Intro first\n\n# Later heading\n", "fallback.md").post
    assert later.title == "fallback"


def test_raw_html_in_markdown_escaped() -> None:
    post = _import(b"Hi <script>alert(1)</script> <b>x</b>\n").post
    assert "<script" not in post.body_html and "<b>" not in post.body_html
    assert "&lt;b&gt;" in post.body_html


def test_unknown_keys_and_slug_normalized_warn() -> None:
    result = _import(b"---\ntitle: T\nslug: Not A Slug\nauthor: me\n---\nx\n")
    assert result.post.slug == "not-a-slug"
    joined = " ".join(result.warnings)
    assert "author" in joined and "normalized" in joined


def test_zip_rewrites_image_refs() -> None:
    md = b"---\ntitle: Pics\ncover: img/cover.png\n---\n![A cat](img/cat.jpg)\n\n![Ext](https://example.com/x.png)\n"
    data = _zip({"post/index.md": md, "post/img/cat.jpg": image_bytes(), "post/img/cover.png": image_bytes("PNG")})
    result = _import(data, "bundle.zip")
    post = result.post
    assert result.warnings == []
    assert post.cover is not None and post.cover.file_name.endswith(".png")
    assert post.media.count() == 2
    cat = post.media.exclude(id=post.cover.id).get()
    assert f'<img src="{cat.url}" alt="A cat">' in post.body_html
    assert '<img src="https://example.com/x.png" alt="Ext">' in post.body_html


def test_zip_missing_image_warning() -> None:
    data = _zip({"a.md": b"![Gone](missing.png)\n\n![Bad](bad.jpg)\n", "bad.jpg": b"not really"})
    result = _import(data, "a.zip")
    joined = " ".join(result.warnings)
    assert "missing.png" in joined and "bad.jpg" in joined
    assert 'alt="Gone"' in result.post.body_html
    assert "missing.png" not in result.post.body_html


def test_md_alone_relative_images_warn() -> None:
    result = _import(b"![x](local.png)\n")
    assert any("local.png" in w for w in result.warnings)


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"../evil.md": b"x"}, "unsafe path"),
        ({"/abs.md": b"x"}, "unsafe path"),
        ({"a.md": b"x", "b.md": b"y"}, "exactly one .md"),
        ({"img.png": b"x"}, "exactly one .md"),
        ({f"f{i}.txt": b"x" for i in range(101)}, "more than 100"),
    ],
    ids=["traversal", "absolute", "two-md", "no-md", "too-many"],
)
def test_zip_limits_and_traversal_rejected(files: dict[str, bytes], message: str) -> None:
    with pytest.raises(importer.ImportRejected, match=message):
        _import(_zip(files), "x.zip")
    assert not Post.objects.exists()


def test_zip_uncompressed_limit(monkeypatch: Any) -> None:
    monkeypatch.setattr(importer, "MAX_ZIP_UNCOMPRESSED", 10)
    with pytest.raises(importer.ImportRejected, match="uncompressed"):
        _import(_zip({"a.md": b"x" * 20}), "x.zip")


def test_upload_size_limit(monkeypatch: Any) -> None:
    with pytest.raises(importer.ImportRejected, match="50 MB"):
        importer.import_upload(io.BytesIO(b"x"), "a.md", importer.MAX_UPLOAD_BYTES + 1)


@pytest.mark.parametrize(
    ("data", "name", "message"),
    [
        (b"x", "post.txt", ".md file or a .zip"),
        (b"\xff\xfe\x00bad", "post.md", "UTF-8"),
        (b"   \n", "post.md", "empty"),
        (b"---\ntitle: [unclosed\n---\nx", "post.md", "valid YAML"),
        (b"---\n- a list\n---\nx", "post.md", "mapping"),
        (b"---\ntitle: 5\n---\nx", "post.md", "must be text"),
        (b"---\nstatus: live\n---\nx", "post.md", "draft or published"),
        (b"---\ndate: yesterday\n---\nx", "post.md", "ISO-8601"),
        (b"---\ntags: {a: 1}\n---\nx", "post.md", "list of text"),
        (b"---\nsummary: " + b"s" * 301 + b"\n---\nx", "post.md", "300"),
        (b"---\ntitle: x\nno closing", "post.md", "closing"),
        (b"PK\x03\x04garbage", "a.zip", "corrupt"),
    ],
    ids=[
        "ext",
        "encoding",
        "empty",
        "yaml",
        "not-mapping",
        "type",
        "status",
        "date",
        "tags",
        "summary-len",
        "unclosed",
        "bad-zip",
    ],
)
def test_malformed_inputs_rejected(data: bytes, name: str, message: str) -> None:
    with pytest.raises(importer.ImportRejected, match=message):
        _import(data, name)
    assert not Post.objects.exists()


def test_date_with_time_and_bom() -> None:
    post = _import("﻿---\ndate: 2024-01-02T03:04:05+00:00\nstatus: published\n---\nx\n".encode()).post
    assert post.published_at == datetime.fromisoformat("2024-01-02T03:04:05+00:00")

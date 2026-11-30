"""Markdown / zip import (LLD §6, FR-28–32). One transaction: failure creates nothing."""

from __future__ import annotations

import datetime as dt
import io
import logging
import posixpath
import re
import stat
import zipfile
from dataclasses import dataclass, field
from typing import IO, Any

import yaml
from django.db import transaction
from django.utils import timezone

from blog import media, posts
from blog.content import markdown_to_html
from blog.models import Media, Post, Section
from blog.slugs import make_slug

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_ZIP_ENTRIES = 100
MAX_ZIP_UNCOMPRESSED = 100 * 1024 * 1024
KNOWN_KEYS = {"title", "slug", "section", "summary", "tags", "date", "status", "cover"}

_IMG_SRC_RE = re.compile(r'(<img\s+src=")([^"]*)(")')
_H1_RE = re.compile(r"^# (.+?)\s*#*\s*$", re.MULTILINE)


class ImportRejected(Exception):
    """The upload can't be imported. `str(exc)` is shown to the admin; nothing was created."""


@dataclass
class ImportResult:
    post: Post
    warnings: list[str] = field(default_factory=list)


@dataclass
class _Source:
    markdown: str
    file_stem: str
    md_dir: str
    zip: zipfile.ZipFile | None


def _decode(raw: bytes, name: str) -> str:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportRejected(f"{name} is not valid UTF-8 text.") from exc
    if not text.strip():
        raise ImportRejected(f"{name} is empty.")
    return text.replace("\r\n", "\n")


def _stem(name: str) -> str:
    base = posixpath.basename(name)
    return base.rsplit(".", 1)[0]


def _read_source(fileobj: IO[bytes], name: str, size: int) -> _Source:
    if size > MAX_UPLOAD_BYTES:
        raise ImportRejected("Upload is larger than 50 MB.")
    lower = name.lower()
    if lower.endswith(".md"):
        return _Source(_decode(fileobj.read(), name), _stem(name), "", None)
    if not lower.endswith(".zip"):
        raise ImportRejected("Upload a .md file or a .zip containing one .md file and its images.")

    try:
        archive = zipfile.ZipFile(io.BytesIO(fileobj.read()))
    except zipfile.BadZipFile as exc:
        raise ImportRejected("The .zip file is corrupt.") from exc
    infos = archive.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise ImportRejected(f"The .zip has more than {MAX_ZIP_ENTRIES} entries.")
    if sum(i.file_size for i in infos) > MAX_ZIP_UNCOMPRESSED:
        raise ImportRejected("The .zip is larger than 100 MB uncompressed.")
    for info in infos:
        entry = info.filename
        parts = entry.replace("\\", "/").split("/")
        if entry.startswith(("/", "\\")) or ".." in parts or re.match(r"^[A-Za-z]:", entry):
            raise ImportRejected(f"The .zip contains an unsafe path: {entry}")
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ImportRejected(f"The .zip contains a symbolic link: {entry}")
    md_files = [i for i in infos if i.filename.lower().endswith(".md") and not i.is_dir()]
    if len(md_files) != 1:
        raise ImportRejected("The .zip must contain exactly one .md file.")
    md = md_files[0]
    return _Source(
        _decode(archive.read(md), md.filename),
        _stem(md.filename),
        posixpath.dirname(md.filename),
        archive,
    )


def _split_front_matter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 3)
    if end == -1:
        if text.rstrip().endswith("\n---"):
            end = text.rstrip().rfind("\n---")
        else:
            raise ImportRejected("Front matter starts with --- but has no closing --- line.")
    raw = text[4:end]
    body = text[end + 5 :]
    try:
        data = yaml.safe_load(raw) if raw.strip() else {}
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 2})" if mark is not None else ""
        raise ImportRejected(f"Front matter is not valid YAML{where}.") from exc
    if not isinstance(data, dict):
        raise ImportRejected("Front matter must be a mapping of key: value pairs.")
    return data, body


def _str_field(meta: dict[str, Any], key: str, max_len: int | None = None) -> str | None:
    if key not in meta or meta[key] is None:
        return None
    value = meta[key]
    if not isinstance(value, str):
        raise ImportRejected(f"Front matter “{key}” must be text.")
    value = value.strip()
    if max_len is not None and len(value) > max_len:
        raise ImportRejected(f"Front matter “{key}” must be at most {max_len} characters.")
    return value


def _date_field(meta: dict[str, Any]) -> dt.datetime | None:
    value = meta.get("date")
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        result = value
    elif isinstance(value, dt.date):
        result = dt.datetime(value.year, value.month, value.day)
    elif isinstance(value, str):
        try:
            result = dt.datetime.fromisoformat(value.strip())
        except ValueError as exc:
            raise ImportRejected("Front matter “date” must be an ISO-8601 date, e.g. 2026-11-30.") from exc
    else:
        raise ImportRejected("Front matter “date” must be a date.")
    if timezone.is_naive(result):
        result = timezone.make_aware(result)
    return result


def _find_section(name: str | None, warnings: list[str]) -> Section:
    uncategorized = Section.uncategorized()
    if not name:
        return uncategorized
    match = Section.objects.filter(slug=make_slug(name)).first() or Section.objects.filter(name__iexact=name).first()
    if match is None:
        warnings.append(f"Section “{name}” does not exist; the post was put in Uncategorized.")
        return uncategorized
    return match


def _zip_image(source: _Source, ref: str) -> tuple[Media | None, str | None]:
    """Process an image referenced relative to the .md file. Returns (media, warning)."""
    if source.zip is None:
        return None, f"Image “{ref}” was not imported (upload a .zip to include local images)."
    path = posixpath.normpath(posixpath.join(source.md_dir, ref.split("#")[0].split("?")[0]))
    try:
        info = source.zip.getinfo(path)
    except KeyError:
        return None, f"Image “{ref}” was not found in the .zip."
    try:
        with source.zip.open(info) as fh:
            return media.process_upload(io.BytesIO(fh.read()), info.file_size), None
    except media.MediaRejected as exc:
        return None, f"Image “{ref}” was skipped: {exc}"


def _is_relative(src: str) -> bool:
    return bool(src) and not re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*:|/)", src)


def import_upload(fileobj: IO[bytes], name: str, size: int) -> ImportResult:
    source = _read_source(fileobj, name, size)
    meta, body_md = _split_front_matter(source.markdown)
    warnings: list[str] = []

    unknown = sorted(set(meta) - KNOWN_KEYS)
    if unknown:
        warnings.append("Ignored unknown front-matter keys: " + ", ".join(unknown) + ".")

    title = _str_field(meta, "title", 200)
    if not title:
        h1 = _H1_RE.search(body_md)
        if h1 and not body_md[: h1.start()].strip():
            title = h1.group(1).strip()[:200]
            body_md = body_md[: h1.start()] + body_md[h1.end() :]
        else:
            title = source.file_stem[:200] or "Untitled"
    summary = _str_field(meta, "summary", 300) or ""
    status = _str_field(meta, "status") or "draft"
    if status not in ("draft", "published"):
        raise ImportRejected("Front matter “status” must be draft or published.")
    published_at = _date_field(meta)

    tags_value = meta.get("tags")
    raw_tags: str | list[str]
    if tags_value is None:
        raw_tags = []
    elif isinstance(tags_value, str):
        raw_tags = tags_value
    elif isinstance(tags_value, list) and all(isinstance(t, (str, int, float)) for t in tags_value):
        raw_tags = [str(t) for t in tags_value]
    else:
        raise ImportRejected("Front matter “tags” must be a list of text values.")
    try:
        tags = posts.parse_tags(raw_tags)
    except posts.TagError as exc:
        raise ImportRejected(str(exc)) from exc

    requested_slug = _str_field(meta, "slug")
    cover_ref = _str_field(meta, "cover")
    section_name = _str_field(meta, "section")

    with transaction.atomic():
        section = _find_section(section_name, warnings)

        base_slug = make_slug(requested_slug or title)
        if requested_slug and base_slug != requested_slug:
            warnings.append(f"Slug “{requested_slug}” was normalized to “{base_slug}”.")
        slug = posts.unique_slug(base_slug) if base_slug else ""
        if base_slug and slug != base_slug:
            warnings.append(f"Slug “{base_slug}” is taken; the post was saved as “{slug}”.")

        html = markdown_to_html(body_md)

        def rewrite(match: re.Match[str]) -> str:
            src = match.group(2)
            if not _is_relative(src):
                return match.group(0)
            item, warning = _zip_image(source, src)
            if warning:
                warnings.append(warning)
            return f"{match.group(1)}{item.url if item else ''}{match.group(3)}"

        html = _IMG_SRC_RE.sub(rewrite, html)

        cover = None
        if cover_ref:
            cover, warning = _zip_image(source, cover_ref) if _is_relative(cover_ref) else (None, None)
            if cover is None:
                warnings.append(warning or f"Cover “{cover_ref}” must be a path inside the .zip.")

        post = posts.save_post(
            None,
            posts.PostData(
                title=title,
                slug=slug,
                section=section,
                summary=summary,
                tags=tags,
                body=html,
                cover=cover,
                published_at=published_at,
            ),
            publish_now=(status == "published"),
        )

    logger.info("import succeeded", extra={"post_id": post.id, "warnings": len(warnings)})
    return ImportResult(post=post, warnings=warnings)

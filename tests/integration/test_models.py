from __future__ import annotations

import pytest
from django.db import IntegrityError, connection, transaction

from blog.models import Post, Section

pytestmark = pytest.mark.django_db


def test_single_uncategorized_system_section() -> None:
    system = Section.uncategorized()
    assert (system.name, system.slug, system.is_system) == ("Uncategorized", "uncategorized", True)
    with pytest.raises(IntegrityError), transaction.atomic():
        Section.objects.create(name="Other", slug="other", is_system=True)


def test_section_name_unique_case_insensitive_and_slug_format() -> None:
    Section.objects.create(name="Tech", slug="tech")
    with pytest.raises(IntegrityError), transaction.atomic():
        Section.objects.create(name="TECH", slug="tech-2")
    with pytest.raises(IntegrityError), transaction.atomic():
        Section.objects.create(name="Bad", slug="Bad Slug")


def test_published_post_requires_date() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Post.objects.create(title="x", slug="x", section=Section.uncategorized(), status="published")


def test_fts5_table_present() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT sql FROM sqlite_master WHERE name = 'post_search'")
        row = cursor.fetchone()
    assert row is not None and "fts5" in row[0].lower()

"""Data model (LLD §2)."""

from __future__ import annotations

from django.db import models
from django.db.models.functions import Lower

from blog.slugs import SLUG_PATTERN

UNCATEGORIZED_SLUG = "uncategorized"


class Section(models.Model):
    name = models.CharField(max_length=100)
    slug = models.CharField(max_length=80, unique=True)
    description = models.TextField(blank=True, max_length=500)
    position = models.IntegerField(default=0)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="section_name_ci_unique"),
            models.UniqueConstraint(
                fields=["is_system"], condition=models.Q(is_system=True), name="single_system_section"
            ),
            models.CheckConstraint(condition=models.Q(slug__regex=SLUG_PATTERN), name="section_slug_format"),
        ]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return f"/sections/{self.slug}/"

    @classmethod
    def uncategorized(cls) -> Section:
        return cls.objects.get(is_system=True)


class Tag(models.Model):
    name = models.CharField(max_length=50)
    slug = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(Lower("name"), name="tag_name_ci_unique")]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return f"/tags/{self.slug}/"


class Media(models.Model):
    file_name = models.CharField(max_length=40, unique=True)
    content_type = models.CharField(max_length=20)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    size_bytes = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.file_name

    @property
    def url(self) -> str:
        return f"/media/{self.file_name}"


class PostQuerySet(models.QuerySet["Post"]):
    def published(self) -> PostQuerySet:
        """The single guest-visibility predicate (HLD §6, scheduled-publishing seam)."""
        return self.filter(status=Post.Status.PUBLISHED)


class Post(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    title = models.CharField(max_length=200)
    slug = models.CharField(max_length=80, unique=True)
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="posts")
    summary = models.CharField(max_length=300, blank=True)
    cover = models.ForeignKey(Media, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    body_html = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    tags = models.ManyToManyField(Tag, blank=True, related_name="posts")
    media = models.ManyToManyField(Media, blank=True, related_name="posts")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    objects = PostQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(slug__regex=SLUG_PATTERN), name="post_slug_format"),
            models.CheckConstraint(condition=models.Q(status__in=["draft", "published"]), name="post_status_valid"),
            models.CheckConstraint(
                condition=models.Q(status="draft") | models.Q(published_at__isnull=False),
                name="published_has_date",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "-published_at"], name="post_status_pub_idx"),
            models.Index(fields=["section", "status", "-published_at"], name="post_section_pub_idx"),
        ]

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return f"/posts/{self.slug}/"

    @property
    def is_published(self) -> bool:
        return self.status == self.Status.PUBLISHED


class LoginAttempt(models.Model):
    """A failed admin login, used for per-IP rate limiting (FR-12)."""

    ip = models.GenericIPAddressField()
    attempted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["ip", "attempted_at"], name="login_attempt_ip_idx")]

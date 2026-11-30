"""Admin forms (LLD §3.2)."""

from __future__ import annotations

from typing import Any

from django import forms
from django.db.models.functions import Lower

from blog import posts
from blog.models import Post, Section
from blog.slugs import MAX_SLUG_LENGTH, is_valid_slug, make_slug

SLUG_HELP = "Lower-case letters, digits and hyphens. Leave blank to generate it."


def _clean_slug(value: str) -> str:
    value = value.strip()
    if value and not is_valid_slug(value):
        raise forms.ValidationError(SLUG_HELP)
    return value


class LoginForm(forms.Form):
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"autocomplete": "username"}))
    password = forms.CharField(
        max_length=1024, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )


class SectionForm(forms.Form):
    name = forms.CharField(max_length=100)
    slug = forms.CharField(max_length=MAX_SLUG_LENGTH, required=False, help_text=SLUG_HELP)
    description = forms.CharField(max_length=500, required=False, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args: Any, instance: Section | None = None, **kwargs: Any) -> None:
        self.instance = instance
        super().__init__(*args, **kwargs)
        if instance is not None and instance.is_system:
            for name in ("name", "slug"):
                self.fields[name].disabled = True
                self.fields[name].required = False

    def _others(self) -> Any:
        qs = Section.objects.all()
        return qs.exclude(id=self.instance.id) if self.instance else qs

    def clean_slug(self) -> str:
        return _clean_slug(self.cleaned_data.get("slug") or "")

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        if self.instance is not None and self.instance.is_system:
            data["name"], data["slug"] = self.instance.name, self.instance.slug
            return data
        name = (data.get("name") or "").strip()
        if not name:
            return data
        slug = data.get("slug") or make_slug(name)
        if not slug:
            self.add_error("slug", "Could not derive a slug from the name; please enter one.")
            return data
        data["name"], data["slug"] = name, slug
        others = self._others()
        if others.annotate(lname=Lower("name")).filter(lname=name.lower()).exists():
            self.add_error("name", "A section with this name already exists.")
        if others.filter(slug=slug).exists():
            self.add_error("slug", "A section with this slug already exists.")
        return data


class PostForm(forms.Form):
    title = forms.CharField(max_length=200)
    slug = forms.CharField(max_length=MAX_SLUG_LENGTH, required=False, help_text=SLUG_HELP)
    section = forms.ModelChoiceField(queryset=Section.objects.order_by("position", "name"), empty_label=None)
    summary = forms.CharField(max_length=300, required=False, widget=forms.Textarea(attrs={"rows": 2}))
    tags = forms.CharField(max_length=600, required=False, help_text="Comma-separated, at most 10.")
    cover = forms.FileField(required=False, help_text="JPEG or PNG, at most 10 MB.")
    remove_cover = forms.BooleanField(required=False)
    body = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 20}))

    def __init__(self, *args: Any, instance: Post | None = None, **kwargs: Any) -> None:
        self.instance = instance
        super().__init__(*args, **kwargs)

    def clean_slug(self) -> str:
        return _clean_slug(self.cleaned_data.get("slug") or "")

    def clean_tags(self) -> list[str]:
        try:
            return posts.parse_tags(self.cleaned_data.get("tags") or "")
        except posts.TagError as exc:
            raise forms.ValidationError(str(exc)) from exc

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        title = data.get("title") or ""
        slug = data.get("slug") or make_slug(title)
        if slug:
            clash = Post.objects.filter(slug=slug)
            if self.instance is not None:
                clash = clash.exclude(id=self.instance.id)
            if clash.exists():
                self.add_error("slug", "Another post already uses this slug.")
        data["slug"] = slug
        return data

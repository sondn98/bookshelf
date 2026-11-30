"""Admin views (LLD §3.2). Access control lives in AdminGuardMiddleware, not here."""

from __future__ import annotations

import logging
from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Max
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from blog import auth, importer, media, posts
from blog.forms import LoginForm, PostForm, SectionForm
from blog.models import Media, Post, Section
from blog.views_public import paginate

logger = logging.getLogger(__name__)


# --- Login / logout -------------------------------------------------------


@require_http_methods(["GET", "HEAD", "POST"])
def login_view(request: HttpRequest) -> HttpResponse:
    next_url = request.POST.get("next") or request.GET.get("next") or "/admin/"
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=False):
        next_url = "/admin/"
    form = LoginForm(request.POST or None)
    error = None
    if request.method == "POST" and form.is_valid():
        try:
            ok = auth.check_password_login(request, form.cleaned_data["username"], form.cleaned_data["password"])
        except auth.LoginLocked:
            return render(request, "blog/errors/429.html", status=429)
        if ok:
            auth.login(request)
            return redirect(next_url)
        error = "Invalid username or password."
    elif request.method == "POST":
        error = "Invalid username or password."
    return render(request, "blog/admin/login.html", {"form": form, "error": error, "next": next_url})


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    auth.logout(request)
    return redirect("/")


# --- Posts ----------------------------------------------------------------


@require_http_methods(["GET", "HEAD"])
def post_list(request: HttpRequest) -> HttpResponse:
    status = request.GET.get("status", "")
    items = Post.objects.select_related("section").order_by("-updated_at", "-id")
    if status in (Post.Status.DRAFT, Post.Status.PUBLISHED):
        items = items.filter(status=status)
    page_obj = paginate(request, items)
    return render(
        request,
        "blog/admin/post_list.html",
        {"posts": page_obj.object_list, "page_obj": page_obj, "status": status,
         "query_prefix": f"status={status}" if status else ""},
    )  # fmt: skip


def _cover_from_form(form: PostForm, current: Media | None) -> Media | None:
    upload = form.cleaned_data.get("cover")
    if upload:
        try:
            return media.process_upload(upload, upload.size)
        except media.MediaRejected as exc:
            form.add_error("cover", str(exc))
            return current
    if form.cleaned_data.get("remove_cover"):
        return None
    return current


def _post_data(form: PostForm, cover: Media | None) -> posts.PostData:
    d = form.cleaned_data
    return posts.PostData(
        title=d["title"],
        slug=d["slug"],
        section=d["section"],
        summary=d.get("summary") or "",
        tags=d["tags"],
        body=d.get("body") or "",
        cover=cover,
    )


@require_http_methods(["GET", "HEAD", "POST"])
def post_new(request: HttpRequest) -> HttpResponse:
    form = PostForm(request.POST or None, request.FILES or None, initial={"section": Section.uncategorized()})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            cover = _cover_from_form(form, None)
            if not form.errors:
                post = posts.save_post(
                    None, _post_data(form, cover), publish_now=request.POST.get("action") == "publish"
                )
                messages.success(request, "Post published." if post.is_published else "Draft saved.")
                return redirect("admin_post_edit", post_id=post.id)
    return render(request, "blog/admin/post_form.html", {"form": form, "post": None})


@require_http_methods(["GET", "HEAD", "POST"])
def post_edit(request: HttpRequest, post_id: int) -> HttpResponse:
    post = get_object_or_404(Post.objects.select_related("cover"), id=post_id)
    initial = {
        "title": post.title,
        "slug": post.slug,
        "section": post.section_id,
        "summary": post.summary,
        "tags": ", ".join(post.tags.values_list("name", flat=True)),
        "body": post.body_html,
    }
    form = PostForm(request.POST or None, request.FILES or None, initial=initial, instance=post)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            cover = _cover_from_form(form, post.cover)
            if not form.errors:
                posts.save_post(post, _post_data(form, cover))
                messages.success(request, "Saved.")
                return redirect("admin_post_edit", post_id=post.id)
    return render(request, "blog/admin/post_form.html", {"form": form, "post": post})


@require_POST
def post_publish(request: HttpRequest, post_id: int) -> HttpResponse:
    post = get_object_or_404(Post, id=post_id)
    posts.publish(post)
    messages.success(request, "Post published.")
    return redirect("admin_post_edit", post_id=post.id)


@require_POST
def post_unpublish(request: HttpRequest, post_id: int) -> HttpResponse:
    post = get_object_or_404(Post, id=post_id)
    posts.unpublish(post)
    messages.success(request, "Post moved back to drafts.")
    return redirect("admin_post_edit", post_id=post.id)


@require_http_methods(["GET", "HEAD", "POST"])
def post_delete(request: HttpRequest, post_id: int) -> HttpResponse:
    post = get_object_or_404(Post, id=post_id)
    if request.method == "POST":
        posts.delete_post(post)
        messages.success(request, f"Deleted “{post.title}”.")
        return redirect("admin_post_list")
    return render(request, "blog/admin/post_confirm_delete.html", {"post": post})


# --- Media ------------------------------------------------------------------


@require_POST
def media_upload(request: HttpRequest) -> HttpResponse:
    upload = request.FILES.get("file")
    if upload is None:
        return JsonResponse({"error": "No file uploaded."}, status=400)
    try:
        item = media.process_upload(upload, upload.size or 0)
    except media.MediaRejected as exc:
        logger.warning("upload rejected", extra={"reason": str(exc)})
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse({"url": item.url, "width": item.width, "height": item.height}, status=201)


# --- Sections ---------------------------------------------------------------


@require_http_methods(["GET", "HEAD"])
def section_list(request: HttpRequest) -> HttpResponse:
    sections = Section.objects.annotate(post_count=Count("posts")).order_by("position", "name")
    return render(request, "blog/admin/section_list.html", {"sections": sections})


@require_http_methods(["GET", "HEAD", "POST"])
def section_new(request: HttpRequest) -> HttpResponse:
    form = SectionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        position = (Section.objects.aggregate(m=Max("position"))["m"] or 0) + 1
        section = Section.objects.create(
            name=d["name"], slug=d["slug"], description=d["description"], position=position
        )
        logger.info("section created", extra={"section_id": section.id})
        messages.success(request, f"Section “{section.name}” created.")
        return redirect("admin_section_list")
    return render(request, "blog/admin/section_form.html", {"form": form, "section": None})


@require_http_methods(["GET", "HEAD", "POST"])
def section_edit(request: HttpRequest, section_id: int) -> HttpResponse:
    section = get_object_or_404(Section, id=section_id)
    initial = {"name": section.name, "slug": section.slug, "description": section.description}
    form = SectionForm(request.POST or None, initial=initial, instance=section)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        section.name, section.slug, section.description = d["name"], d["slug"], d["description"]
        section.save()
        logger.info("section updated", extra={"section_id": section.id})
        messages.success(request, "Section saved.")
        return redirect("admin_section_list")
    return render(request, "blog/admin/section_form.html", {"form": form, "section": section})


@require_POST
def section_move(request: HttpRequest, section_id: int) -> HttpResponse:
    direction = request.POST.get("direction")
    if direction not in ("up", "down"):
        return HttpResponseBadRequest("direction must be up or down")
    with transaction.atomic():
        ordered = list(Section.objects.order_by("position", "name"))
        index = next((i for i, s in enumerate(ordered) if s.id == section_id), None)
        if index is None:
            return render(request, "blog/errors/404.html", status=404)
        other = index - 1 if direction == "up" else index + 1
        if 0 <= other < len(ordered):
            ordered[index], ordered[other] = ordered[other], ordered[index]
            for position, section in enumerate(ordered):
                if section.position != position:
                    section.position = position
                    section.save(update_fields=["position"])
    return redirect("admin_section_list")


@require_http_methods(["GET", "HEAD", "POST"])
def section_delete(request: HttpRequest, section_id: int) -> HttpResponse:
    section = get_object_or_404(Section, id=section_id)
    if section.is_system:
        raise PermissionDenied("The Uncategorized section cannot be deleted.")
    count = section.posts.count()
    if request.method == "POST":
        with transaction.atomic():
            moved = Post.objects.filter(section=section).update(section=Section.uncategorized())
            section.delete()
        logger.info("section deleted", extra={"section_id": section_id, "moved_posts": moved})
        messages.success(request, f"Section deleted; {moved} post(s) moved to Uncategorized.")
        return redirect("admin_section_list")
    return render(request, "blog/admin/section_confirm_delete.html", {"section": section, "count": count})


# --- Import -------------------------------------------------------------------


@require_http_methods(["GET", "HEAD", "POST"])
def import_view(request: HttpRequest) -> HttpResponse:
    context: dict[str, Any] = {}
    if request.method == "POST":
        upload = request.FILES.get("file")
        if upload is None:
            context["error"] = "Choose a .md or .zip file to import."
        else:
            try:
                result = importer.import_upload(upload, upload.name or "", upload.size or 0)
            except importer.ImportRejected as exc:
                logger.warning("import rejected", extra={"reason": str(exc)})
                context["error"] = str(exc)
            else:
                messages.success(
                    request, f"Imported “{result.post.title}” as {result.post.get_status_display().lower()}."
                )
                for warning in result.warnings:
                    messages.warning(request, warning)
                return redirect("admin_post_edit", post_id=result.post.id)
    return render(request, "blog/admin/import_form.html", context, status=200)

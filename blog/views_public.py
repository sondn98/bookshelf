"""Guest-facing views (LLD §3.1)."""

from __future__ import annotations

import logging
import os
import tempfile
from typing import Any
from urllib.parse import urlencode

from django.conf import settings
from django.core.paginator import EmptyPage, Page, PageNotAnInteger, Paginator
from django.db import connection
from django.db.models import QuerySet
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from blog import auth
from blog import search as search_index
from blog.models import Post, Section, Tag

logger = logging.getLogger(__name__)

PAGE_SIZE = 10


def paginate(request: HttpRequest, items: Any) -> Page[Any]:
    paginator = Paginator(items, PAGE_SIZE, allow_empty_first_page=True)
    try:
        return paginator.page(request.GET.get("page", "1"))
    except (EmptyPage, PageNotAnInteger) as exc:
        raise Http404("No such page") from exc


def _listing(posts: QuerySet[Post]) -> QuerySet[Post]:
    return posts.select_related("section", "cover").prefetch_related("tags").order_by("-published_at", "-id")


def _canonical(request: HttpRequest, path: str) -> str:
    return settings.BOOKSHELF_SITE_URL + path


@require_safe
def home(request: HttpRequest) -> HttpResponse:
    page_obj = paginate(request, _listing(Post.objects.published()))
    return render(
        request,
        "blog/home.html",
        {"posts": page_obj.object_list, "page_obj": page_obj, "canonical_url": _canonical(request, "/")},
    )


@require_safe
def post_detail(request: HttpRequest, slug: str) -> HttpResponse:
    posts = Post.objects.select_related("section", "cover").prefetch_related("tags")
    if not auth.is_admin(request):
        posts = posts.published()
    post = get_object_or_404(posts, slug=slug)
    return render(
        request,
        "blog/post_detail.html",
        {
            "post": post,
            "canonical_url": _canonical(request, post.get_absolute_url()),
            "current_section_slug": post.section.slug,
        },
    )


@require_safe
def section_detail(request: HttpRequest, slug: str) -> HttpResponse:
    section = get_object_or_404(Section, slug=slug)
    page_obj = paginate(request, _listing(Post.objects.published().filter(section=section)))
    return render(
        request,
        "blog/section_detail.html",
        {
            "section": section,
            "posts": page_obj.object_list,
            "page_obj": page_obj,
            "canonical_url": _canonical(request, section.get_absolute_url()),
            "current_section_slug": section.slug,
        },
    )


@require_safe
def tag_detail(request: HttpRequest, slug: str) -> HttpResponse:
    tag = get_object_or_404(Tag, slug=slug)
    posts = Post.objects.published().filter(tags=tag)
    if not posts.exists():
        raise Http404("Tag has no published posts")
    page_obj = paginate(request, _listing(posts))
    return render(
        request,
        "blog/tag_detail.html",
        {
            "tag": tag,
            "posts": page_obj.object_list,
            "page_obj": page_obj,
            "canonical_url": _canonical(request, tag.get_absolute_url()),
        },
    )


@require_safe
def search(request: HttpRequest) -> HttpResponse:
    query = request.GET.get("q", "").strip()[: search_index.MAX_QUERY_LENGTH]
    context: dict[str, Any] = {"query": query, "canonical_url": _canonical(request, "/search/")}
    if query:
        ids = search_index.search_ids(query)
        page_obj = paginate(request, ids)
        by_id = {p.id: p for p in _listing(Post.objects.published().filter(id__in=page_obj.object_list))}
        context.update(
            posts=[by_id[i] for i in page_obj.object_list if i in by_id],
            page_obj=page_obj,
            query_prefix=urlencode({"q": query}),
        )
    return render(request, "blog/search.html", context)


@require_safe
def robots_txt(request: HttpRequest) -> HttpResponse:
    lines = ["User-agent: *", "Disallow: /admin/", f"Sitemap: {settings.BOOKSHELF_SITE_URL}/sitemap.xml", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


@require_safe
def healthz(request: HttpRequest) -> HttpResponse:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        fd, path = tempfile.mkstemp(dir=settings.MEDIA_ROOT, prefix=".healthz-")
        os.close(fd)
        os.unlink(path)
    except Exception:
        logger.exception("health check failed")
        return HttpResponse("unavailable", status=503, content_type="text/plain")
    return HttpResponse("ok", content_type="text/plain")


def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    logger.warning("csrf failure", extra={"path": request.path})
    return render(
        request, "blog/errors/403.html", {"reason": "Your form expired. Go back, reload and try again."}, status=403
    )


def error_400(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render(request, "blog/errors/400.html", status=400)


def error_403(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render(request, "blog/errors/403.html", status=403)


def error_404(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render(request, "blog/errors/404.html", status=404)


def error_500(request: HttpRequest) -> HttpResponse:
    # No context processors: must not depend on the DB being healthy.
    from django.template import loader

    return HttpResponse(loader.get_template("blog/errors/500.html").render({}), status=500)

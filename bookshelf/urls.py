from django.conf import settings
from django.urls import URLPattern, URLResolver, include, path, re_path
from django.views.static import serve

urlpatterns: list[URLPattern | URLResolver] = [
    path("admin/", include("blog.urls_admin")),
    path("", include("blog.urls")),
]

if settings.DEBUG:
    # In production Caddy serves /media/ straight from the volume (LLD §7).
    urlpatterns.append(
        re_path(r"^media/(?P<path>[0-9a-f]{32}\.(?:jpg|png))$", serve, {"document_root": settings.MEDIA_ROOT})
    )

handler400 = "blog.views_public.error_400"
handler403 = "blog.views_public.error_403"
handler404 = "blog.views_public.error_404"
handler500 = "blog.views_public.error_500"

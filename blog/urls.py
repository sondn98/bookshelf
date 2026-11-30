from django.contrib.sitemaps.views import sitemap
from django.urls import path
from django.views.decorators.http import require_safe

from blog import views_public
from blog.feeds import LatestPostsFeed
from blog.sitemaps import SITEMAPS

urlpatterns = [
    path("", views_public.home, name="home"),
    path("posts/<slug:slug>/", views_public.post_detail, name="post_detail"),
    path("sections/<slug:slug>/", views_public.section_detail, name="section_detail"),
    path("tags/<slug:slug>/", views_public.tag_detail, name="tag_detail"),
    path("search/", views_public.search, name="search"),
    path("feed.xml", require_safe(LatestPostsFeed()), name="feed"),
    path("sitemap.xml", require_safe(sitemap), {"sitemaps": SITEMAPS}, name="sitemap"),
    path("robots.txt", views_public.robots_txt, name="robots"),
    path("healthz", views_public.healthz, name="healthz"),
]

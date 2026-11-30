from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from blog import posts
from blog.models import Post, Section

pytestmark = pytest.mark.django_db


def _age(post: Post, days: int) -> None:
    Post.objects.filter(id=post.id).update(published_at=timezone.now() - timedelta(days=days))


def test_home_lists_latest_published_10(client: Any, make_post: Any) -> None:
    for i in range(12):
        _age(make_post(f"Post {i}"), days=i)
    response = client.get("/")
    assert response.status_code == 200
    titles = [p.title for p in response.context["posts"]]
    assert titles == [f"Post {i}" for i in range(10)]


def test_home_pagination_and_404(client: Any, make_post: Any) -> None:
    for i in range(11):
        _age(make_post(f"Post {i}"), days=i)
    page2 = client.get("/?page=2")
    assert [p.title for p in page2.context["posts"]] == ["Post 10"]
    assert client.get("/?page=3").status_code == 404
    assert client.get("/?page=abc").status_code == 404
    assert client.get("/").status_code == 200


def test_home_empty_is_200(client: Any, db: None) -> None:
    assert client.get("/").status_code == 200


def test_home_excludes_drafts(client: Any, make_post: Any) -> None:
    make_post("Visible")
    make_post("Secret draft", publish=False)
    content = client.get("/").content.decode()
    assert "Visible" in content
    assert "Secret draft" not in content


def test_post_page_renders_fields(client: Any, make_post: Any, make_section: Any) -> None:
    tech = make_section("Tech")
    post = make_post(
        "My trip",
        section=tech,
        summary="Short",
        tags=["Travel", "Food"],
        body="<p>Hello <a href='https://x.example'>x</a></p>",
    )
    response = client.get(f"/posts/{post.slug}/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "<h1>My trip</h1>" in html
    assert 'href="/sections/tech/"' in html
    assert 'href="/tags/travel/"' in html and 'href="/tags/food/"' in html
    assert '<a href="https://x.example" rel="noopener noreferrer">x</a>' in html


def test_post_title_is_escaped(client: Any, make_post: Any) -> None:
    post = make_post("<script>alert(1)</script>", slug="xss")
    html = client.get(f"/posts/{post.slug}/").content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_draft_404_for_guest(client: Any, make_post: Any) -> None:
    post = make_post("Draft", publish=False)
    response = client.get(f"/posts/{post.slug}/")
    assert response.status_code == 404
    assert "Draft" not in response.content.decode().split("<main", 1)[1]


def test_unknown_post_404(client: Any, db: None) -> None:
    assert client.get("/posts/nope/").status_code == 404


def test_section_page_lists_published(client: Any, make_post: Any, make_section: Any) -> None:
    tech, travel = make_section("Tech"), make_section("Travel")
    make_post("In tech", section=tech)
    make_post("In travel", section=travel)
    make_post("Tech draft", section=tech, publish=False)
    response = client.get("/sections/tech/")
    assert [p.title for p in response.context["posts"]] == ["In tech"]


def test_unknown_section_404(client: Any, db: None) -> None:
    assert client.get("/sections/nope/").status_code == 404


def test_tag_page(client: Any, make_post: Any) -> None:
    make_post("Tagged", tags=["Python"])
    make_post("Other")
    response = client.get("/tags/python/")
    assert response.status_code == 200
    assert [p.title for p in response.context["posts"]] == ["Tagged"]


def test_tag_without_published_posts_404(client: Any, make_post: Any) -> None:
    make_post("Draft", tags=["Hidden"], publish=False)
    assert client.get("/tags/hidden/").status_code == 404
    assert "/tags/hidden/" not in client.get("/").content.decode()


def test_post_meta_og_tags(client: Any, make_post: Any) -> None:
    post = make_post("Meta post", summary="A summary")
    html = client.get(f"/posts/{post.slug}/").content.decode()
    assert '<meta name="description" content="A summary">' in html
    assert f'<link rel="canonical" href="http://testserver/posts/{post.slug}/">' in html
    assert '<meta property="og:title" content="Meta post">' in html
    assert '<meta property="og:description" content="A summary">' in html
    assert '<meta property="og:type" content="article">' in html
    assert f'<meta property="og:url" content="http://testserver/posts/{post.slug}/">' in html


def test_post_og_image_when_cover(client: Any, make_post: Any) -> None:
    import io

    from blog import media
    from tests.helpers import image_bytes

    data = image_bytes()
    cover = media.process_upload(io.BytesIO(data), len(data))
    post = make_post("Covered", cover=cover)
    html = client.get(f"/posts/{post.slug}/").content.decode()
    assert f'<meta property="og:image" content="http://testserver{cover.url}">' in html


def test_list_meta_canonical(client: Any, make_section: Any) -> None:
    make_section("Tech")
    assert '<link rel="canonical" href="http://testserver/">' in client.get("/").content.decode()
    assert (
        '<link rel="canonical" href="http://testserver/sections/tech/">'
        in client.get("/sections/tech/").content.decode()
    )


def test_themed_404_500_no_traceback(client: Any, db: None, monkeypatch: Any) -> None:
    not_found = client.get("/definitely/missing/")
    assert not_found.status_code == 404
    assert "Page not found" in not_found.content.decode()

    from blog import views_public

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(views_public, "_listing", boom)
    client.raise_request_exception = False
    error = client.get("/")
    assert error.status_code == 500
    body = error.content.decode()
    assert "Something went wrong" in body
    assert "secret internal detail" not in body and "Traceback" not in body


def test_uncategorized_section_exists_and_posts_default_there(make_post: Any) -> None:
    post = make_post("Default")
    assert post.section == Section.uncategorized()
    assert posts  # module import used by fixtures

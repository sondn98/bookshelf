from __future__ import annotations

from typing import Any

import pytest

from blog import posts
from blog.models import Post
from blog.search import build_match_expression

pytestmark = pytest.mark.django_db


def _titles(client: Any, q: str) -> list[str]:
    response = client.get("/search/", {"q": q})
    assert response.status_code == 200
    return [p.title for p in response.context.get("posts", [])]


def test_search_finds_published_by_title_body_tag(client: Any, make_post: Any) -> None:
    make_post("Kubernetes notes", body="<p>about clusters</p>")
    make_post("Cooking", body="<p>A recipe for pho broth</p>")
    make_post("Travel diary", tags=["Vietnam"])
    assert _titles(client, "kubernetes") == ["Kubernetes notes"]
    assert _titles(client, "broth") == ["Cooking"]
    assert _titles(client, "vietnam") == ["Travel diary"]
    assert _titles(client, "kube") == ["Kubernetes notes"]  # prefix match


def test_search_excludes_drafts(client: Any, make_post: Any) -> None:
    make_post("Secret", body="<p>zebra</p>", publish=False)
    assert _titles(client, "zebra") == []


def test_search_reflects_edit_unpublish_delete(client: Any, make_post: Any) -> None:
    post = make_post("First", body="<p>alpha</p>")
    assert _titles(client, "alpha") == ["First"]
    data = posts.PostData(
        title="First", slug=post.slug, section=post.section, summary="", tags=[], body="<p>beta</p>", cover=None
    )
    posts.save_post(post, data)
    assert _titles(client, "alpha") == []
    assert _titles(client, "beta") == ["First"]
    posts.unpublish(post)
    assert _titles(client, "beta") == []
    posts.publish(post)
    assert _titles(client, "beta") == ["First"]
    posts.delete_post(Post.objects.get(id=post.id))
    assert _titles(client, "beta") == []


def test_search_diacritics_insensitive(client: Any, make_post: Any) -> None:
    make_post("Hà Nội mùa thu")
    assert _titles(client, "ha noi") == ["Hà Nội mùa thu"]
    assert _titles(client, "Hà Nội") == ["Hà Nội mùa thu"]


def test_search_empty_and_no_results(client: Any, make_post: Any) -> None:
    make_post("Something")
    empty = client.get("/search/")
    assert empty.status_code == 200 and "posts" not in empty.context
    assert "No results." in client.get("/search/", {"q": "nothingmatches"}).content.decode()


@pytest.mark.parametrize("q", ['"', "AND OR NOT", "title:x", "a* NEAR(b)", "(((", "-x", "^x", "{a b}: c"])
def test_search_query_syntax_is_neutralized(client: Any, make_post: Any, q: str) -> None:
    make_post("Title x")
    response = client.get("/search/", {"q": q})
    assert response.status_code == 200


def test_build_match_expression_quotes_terms() -> None:
    assert build_match_expression('foo "bar" OR baz*') == '"foo"* "bar"* "OR"* "baz"*'
    assert build_match_expression("!!!") == ""

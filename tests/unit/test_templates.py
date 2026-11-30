from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[2] / "blog" / "templates"


def test_safe_filter_only_in_post_body() -> None:
    uses = []
    for template in TEMPLATES.rglob("*.html"):
        for line in template.read_text().splitlines():
            if "|safe" in line or "autoescape off" in line:
                uses.append((template.relative_to(TEMPLATES).as_posix(), line.strip()))
    assert uses == [("blog/post_detail.html", '<div class="post-body">{{ post.body_html|safe }}</div>')]

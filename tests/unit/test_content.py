from __future__ import annotations

from pathlib import Path

import pytest

from blog.content import highlight_code_blocks, html_to_text, markdown_to_html, prepare_body, sanitize

FIXTURES = Path(__file__).parent.parent / "fixtures"

XSS_CORPUS = [
    "<script>alert(1)</script>",
    "<img src=x onerror=alert(1)>",
    '<img src="/media/a.jpg" onerror="alert(1)">',
    '<a href="javascript:alert(1)">x</a>',
    '<a href="JaVaScRiPt:alert(1)">x</a>',
    '<a href="data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==">x</a>',
    '<a href="vbscript:msgbox(1)">x</a>',
    "<svg onload=alert(1)><circle/></svg>",
    '<iframe src="https://evil.example"></iframe>',
    "<style>body{background:url(javascript:alert(1))}</style>",
    '<p style="background:url(javascript:alert(1))">x</p>',
    "<object data=x></object><embed src=x>",
    "<form action=https://evil><input name=a></form>",
    '<math><mi xlink:href="javascript:alert(1)">x</mi></math>',
    '"><script>alert(1)</script>',
    "<scr<script>ipt>alert(1)</scr</script>ipt>",
    "<<img src=x onerror=alert(1)//>",
    '<p class="x" onclick="alert(1)">x</p>',
    "<details open ontoggle=alert(1)>",
    '<img src="data:image/png;base64,AAAA">',
    '<a href="&#106;avascript:alert(1)">x</a>',
    "<base href=https://evil/>",
    "<meta http-equiv=refresh content='0;url=https://evil'>",
    "<!-- <script>alert(1)</script> -->",
    '<noscript><p title="</noscript><img src=x onerror=alert(1)>"></noscript>',
]

DANGEROUS = ("<script", "onerror", "onload", "onclick", "ontoggle", "javascript:", "vbscript:",
             "<iframe", "<style", "style=", "<svg", "<object", "<embed", "<form", "<base",
             "<meta", "data:", "<!--")  # fmt: skip


@pytest.mark.parametrize("payload", XSS_CORPUS)
def test_xss_corpus_neutralized(payload: str) -> None:
    out = prepare_body(payload).lower()
    for marker in DANGEROUS:
        assert marker not in out, (payload, out)


def test_allowlist_preserves_supported_elements() -> None:
    body = (
        '<h2 class="align-center">H</h2><p>t <strong>b</strong> <em>i</em> <s>s</s> <code>c</code><br></p>'
        "<ul><li>u</li></ul><ol><li>o</li></ol><blockquote><p>q</p></blockquote><hr>"
        '<table><thead><tr><th class="align-right">h</th></tr></thead><tbody><tr><td>d</td></tr></tbody></table>'
        '<p><img src="/media/abc.jpg" alt="A" width="10" height="20"></p>'
    )
    assert sanitize(body) == body


def test_h1_and_unknown_classes_and_cell_spans_removed() -> None:
    out = sanitize('<h1>T</h1><p class="evil">x</p><td colspan="2" rowspan="2">c</td>')
    assert "<h1" not in out
    assert 'class="evil"' not in out
    assert "colspan" not in out and "rowspan" not in out


def test_links_get_rel_and_keep_allowed_schemes() -> None:
    out = sanitize('<a href="https://x.example" title="t">a</a><a href="mailto:a@b.c">m</a><a href="/posts/x/">i</a>')
    assert out.count('rel="noopener noreferrer"') == 3
    assert 'href="https://x.example"' in out and 'href="mailto:a@b.c"' in out and 'href="/posts/x/"' in out


@pytest.mark.parametrize(
    ("src", "kept"),
    [("/media/a.png", True), ("https://img.example/a.png", True), ("http://img.example/a.png", False),
     ("relative.png", False), ("//evil.example/a.png", False)],
)  # fmt: skip
def test_img_src_restricted(src: str, kept: bool) -> None:
    out = sanitize(f'<img src="{src}" alt="a">')
    assert (f'src="{src}"' in out) is kept
    assert 'alt="a"' in out


def test_highlight_python_block_and_idempotent() -> None:
    src = '<pre><code class="language-python">def f(x):\n    return x &lt; 1\n</code></pre>'
    once = prepare_body(src)
    assert '<pre class="code"><code class="language-python">' in once
    assert '<span class="k">def</span>' in once
    assert "&lt;" in once
    assert prepare_body(once) == once


def test_highlight_unknown_language_is_plain_escaped() -> None:
    out = highlight_code_blocks('<pre><code class="language-nope">a &lt;b&gt;</code></pre>')
    assert out == '<pre class="code"><code class="language-nope">a &lt;b&gt;</code></pre>'


def test_highlight_cannot_smuggle_markup() -> None:
    src = '<pre><code class="language-python">&lt;script&gt;alert(1)&lt;/script&gt;</code></pre>'
    out = prepare_body(src)
    assert "<script" not in out
    assert "&lt;" in out


def test_markdown_gfm_table_code_strike_and_raw_html_escaped() -> None:
    md = "| a | b |\n|:-|-:|\n| 1 | 2 |\n\n```python\nx = 1\n```\n\n~~old~~ <b>raw</b>\n"
    out = prepare_body(markdown_to_html(md))
    assert "<table>" in out and "<td>1</td>" in out
    assert '<code class="language-python">' in out
    assert "<s>old</s>" in out
    assert "&lt;b&gt;raw&lt;/b&gt;" in out


def test_html_to_text() -> None:
    assert html_to_text("<p>Hello <strong>w&amp;rld</strong></p><script>x()</script>") == "Hello w&rld"


@pytest.mark.parametrize("fixture", sorted((FIXTURES / "editor").glob("*.html")), ids=lambda p: p.stem)
def test_editor_roundtrip_fixtures(fixture: Path) -> None:
    """Editor output (R-1) must survive sanitization unchanged, apart from highlighting."""
    original = fixture.read_text().strip()
    expected_file = fixture.with_suffix(".expected")
    expected = expected_file.read_text().strip() if expected_file.exists() else original
    assert prepare_body(original) == expected

"""Content pipeline (LLD §6). Pure functions, no DB or request access.

Every stored body goes through `prepare_body()` = highlight → sanitize.
"""

from __future__ import annotations

import html
import re

import nh3
from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

ALIGN_CLASSES = frozenset({"align-left", "align-center", "align-right"})
_LANG_RE = re.compile(r"^language-[\w+#-]{1,30}$")
_TOKEN_CLASS_RE = re.compile(r"^[a-z0-9]{1,4}( [a-z0-9]{1,4})*$")
_CODE_BLOCK_RE = re.compile(
    r"<pre[^>]*>\s*<code(?:\s+class=\"language-([\w+#-]{1,30})\")?[^>]*>(.*?)</code>\s*</pre>",
    re.DOTALL | re.IGNORECASE,
)
_TAG_RE = re.compile(r"<[^>]+>")

ALLOWED_TAGS = {
    "p", "br", "h2", "h3", "h4", "strong", "em", "s", "code", "pre", "a",
    "ul", "ol", "li", "blockquote", "hr", "img", "span",
    "table", "thead", "tbody", "tr", "th", "td",
}  # fmt: skip
ALLOWED_ATTRIBUTES = {
    "p": {"class"},
    "h2": {"class"},
    "h3": {"class"},
    "h4": {"class"},
    "th": {"class"},
    "td": {"class"},
    "code": {"class"},
    "pre": {"class"},
    "span": {"class"},
    "a": {"href", "title"},
    "img": {"src", "alt", "width", "height"},
}

_markdown = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
_formatter = HtmlFormatter(nowrap=True)


def markdown_to_html(md: str) -> str:
    """CommonMark + GFM tables/strikethrough. Raw HTML in the source is escaped."""
    return str(_markdown.render(md))


def _highlight_match(match: re.Match[str]) -> str:
    lang = match.group(1)
    # Drop any spans from an earlier highlight, then decode entities to raw code.
    code = html.unescape(_TAG_RE.sub("", match.group(2)))
    lexer = None
    if lang:
        try:
            lexer = get_lexer_by_name(lang)
        except ClassNotFound:
            lexer = None
    body = highlight(code, lexer, _formatter).rstrip("\n") if lexer else html.escape(code, quote=False)
    cls = f' class="language-{lang}"' if lang else ""
    return f'<pre class="code"><code{cls}>{body}</code></pre>'


def highlight_code_blocks(body: str) -> str:
    """Server-side Pygments highlighting; idempotent (re-highlighting gives the same output)."""
    return _CODE_BLOCK_RE.sub(_highlight_match, body)


def _attribute_filter(tag: str, attr: str, value: str) -> str | None:
    if attr == "class":
        if tag in ("p", "h2", "h3", "h4", "th", "td"):
            return value if value in ALIGN_CLASSES else None
        if tag == "code":
            return value if _LANG_RE.match(value) else None
        if tag == "pre":
            return value if value == "code" else None
        if tag == "span":
            return value if _TOKEN_CLASS_RE.match(value) else None
        return None
    if tag == "img" and attr == "src":
        return value if value.startswith("/media/") or value.startswith("https://") else None
    if tag == "img" and attr in ("width", "height"):
        return value if value.isdigit() else None
    return value


def sanitize(body: str) -> str:
    """Allow-list sanitizer; the only XSS choke point for stored bodies (FR-26)."""
    return nh3.clean(
        body,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        attribute_filter=_attribute_filter,
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer",
        strip_comments=True,
    )


def prepare_body(body: str) -> str:
    return sanitize(highlight_code_blocks(body))


def html_to_text(body: str) -> str:
    text = html.unescape(nh3.clean(body, tags=set()))
    return " ".join(text.split())

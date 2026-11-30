"""NFR-5: every text/background token pair meets WCAG 2.x AA in both themes (LLD §9.3)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

CSS = (Path(__file__).resolve().parents[2] / "blog" / "static" / "blog" / "css" / "site.css").read_text()


def _block(selector_regex: str) -> dict[str, str]:
    match = re.search(selector_regex + r"\s*\{(.*?)\}", CSS, re.DOTALL)
    assert match, selector_regex
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", match.group(1)))


THEMES = {
    "dark": _block(r':root,\s*\[data-theme="dark"\]'),
    "light": _block(r'\[data-theme="light"\]'),
}


def _luminance(hex_color: str) -> float:
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# (foreground token, background token, minimum ratio)
PAIRS = [
    ("text", "bg", 4.5), ("text", "surface", 4.5),
    ("muted", "bg", 4.5), ("muted", "surface", 4.5),
    ("link", "bg", 4.5), ("link", "surface", 4.5),
    ("danger", "bg", 4.5), ("danger", "surface", 4.5),
    ("accent", "bg", 3.0), ("control-border", "bg", 3.0), ("control-border", "surface", 3.0),
    ("bg", "accent", 4.5),  # button text on accent
    ("tk-keyword", "surface", 4.5), ("tk-string", "surface", 4.5), ("tk-comment", "surface", 4.5),
    ("tk-number", "surface", 4.5), ("tk-function", "surface", 4.5), ("tk-type", "surface", 4.5),
]  # fmt: skip


@pytest.mark.parametrize("theme", sorted(THEMES))
@pytest.mark.parametrize(("fg", "bg", "minimum"), PAIRS)
def test_contrast(theme: str, fg: str, bg: str, minimum: float) -> None:
    tokens = THEMES[theme]
    ratio = contrast(tokens[fg], tokens[bg])
    assert ratio >= minimum, f"{theme}: {fg} on {bg} = {ratio:.2f} < {minimum}"


def test_both_themes_define_the_same_tokens() -> None:
    assert set(THEMES["dark"]) == set(THEMES["light"])

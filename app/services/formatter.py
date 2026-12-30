"""Render the same news draft as HTML or plain text without temporary markers."""

import html
import re
from collections.abc import Iterator
from html.entities import html5

LINK_RE = re.compile(
    r"""<a\s+href=(["'])(https?://[^\s"'<>]+)\1>(.*?)</a>""",
    re.IGNORECASE | re.DOTALL,
)
STYLE_RE = re.compile(r"(</?[bi]>)", re.IGNORECASE | re.ASCII)
TAG_RE = re.compile(r"</?[A-Za-z][\w:.-]*(?:\s[^<>]*)?/?>")
ENTITY_RE = re.compile(
    r"&(?:#(?:[0-9]{1,10}|[xX][0-9a-fA-F]{1,8})|[A-Za-z][A-Za-z0-9]*);"
)


def _style_tags(text: str) -> Iterator[re.Match[str]]:
    """The renderer flattens link labels, so their styles do not span the link."""
    start = 0
    for link in LINK_RE.finditer(text):
        yield from STYLE_RE.finditer(text, start, link.start())
        start = link.end()
    yield from STYLE_RE.finditer(text, start)


def style_warning(text: str) -> str | None:
    """Locate the first crossing, extra or unfinished emphasis tag."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    def location(start: int) -> str:
        # Count Unicode code points in the source, not UTF-8 bytes.
        line = text.count("\n", 0, start) + 1
        column = start - text.rfind("\n", 0, start)
        return f"Строка {line}, знак {column}. "

    stack: list[tuple[str, int]] = []
    for token in _style_tags(text):
        tag = token[0][-2].lower()
        if token[0][1] != "/":
            stack.append((tag, token.start()))
        elif not stack:
            return location(token.start()) + f"Лишний тег </{tag}>."
        elif stack[-1][0] != tag:
            expected = stack[-1][0]
            return location(token.start()) + f"Перед </{tag}> закройте </{expected}>."
        else:
            stack.pop()

    if stack:
        tag, start = stack[-1]
        return location(start) + f"Не хватает </{tag}>."
    return None


def _decode(text: str) -> str:
    """Decode complete entities once. A query like ?x=1&copy=2 stays intact."""

    def decode(match: re.Match) -> str:
        value = match.group()
        if value.startswith("&#"):
            return html.unescape(value)
        return html5.get(value[1:], value)

    return ENTITY_RE.sub(decode, text)


def _plain(text: str) -> str:
    return _decode(TAG_RE.sub("", text))


def _rich(text: str) -> str:
    # Recognize author-supplied tags before decoding entities so &lt;b&gt;
    # always denotes literal text and never becomes active formatting.
    return "".join(
        part.lower() if i % 2 else html.escape(_decode(part), quote=False)
        for i, part in enumerate(STYLE_RE.split(text))
    )


def _render(text: str, *, rich: bool) -> str:
    # Browser forms normalize newlines to CRLF. Count the same payload as
    # a UTF-8 draft opened from disk and keep the preview in sync.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = []
    render_text = _rich if rich else _plain
    start = 0

    for match in LINK_RE.finditer(text):
        parts.append(render_text(text[start : match.start()]))
        url = _decode(match.group(2))
        label = _plain(match.group(3)).strip() or url
        if rich:
            parts.append(
                f'<a href="{html.escape(url, quote=True)}">'
                f"{html.escape(label, quote=False)}</a>"
            )
        else:
            parts.append(url if label == url else f"{label} ({url})")
        start = match.end()

    parts.append(render_text(text[start:]))
    return "".join(parts)


def prepare_html_text(text: str) -> str:
    """Keep bold, italic and HTTP(S) links for Telegram and MAX."""
    return _render(text, rich=True)


def strip_html_formatting(text: str) -> str:
    """Keep both link labels and destinations in VK plain text."""
    return _render(text, rich=False)

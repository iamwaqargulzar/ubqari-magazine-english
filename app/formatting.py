"""XSS-safe HTML formatters for magazine article prose, snippets, and AI chat answers."""

from __future__ import annotations

import html
import re
from typing import Any

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^\*\n]+?)\*(?!\*)")
_URL_RE = re.compile(r"https?://(?:(?!&(?:quot|lt|gt|#x27);)[^\s<>*])+(?<![.,;:!?)])")
_CITE_RE = re.compile(r"\[([a-zA-Z0-9_-]{4,40})\]")


def _format_inline(escaped_text: str) -> str:
    s = _BOLD_RE.sub(r"<strong>\1</strong>", escaped_text)
    s = _ITALIC_RE.sub(r"<em>\1</em>", s)
    return _link_escaped(s)


def link_urls(text: str) -> str:
    """Escape plain text and turn its http(s) addresses into links."""
    return _link_escaped(html.escape(text))


def _link_escaped(escaped: str) -> str:
    return _URL_RE.sub(r'<a class="link" href="\g<0>" target="_blank" rel="noopener">\g<0></a>', escaped)


def render_snippet_html(raw_snippet: str) -> str:
    """Safely render FTS5 snippet markers [[...]] as <mark> elements."""
    if not raw_snippet:
        return ""
    plain = re.sub(r"\*\*|`|#{2,}\s*", "", raw_snippet)  # snippets cut Markdown mid-pair, so drop the marks
    escaped = html.escape(plain)
    escaped = escaped.replace("[[", "<mark>").replace("]]", "</mark>")
    return escaped


def render_prose_html(text: str) -> str:
    """Convert plain-text / lightweight Markdown article prose to safe HTML."""
    if not text:
        return ""
    blocks = re.split(r"\n{2,}", text.strip())
    out: list[str] = []

    for block in blocks:
        lines = [ln.rstrip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue

        # Check for markdown heading at start of block
        if len(lines) == 1 and lines[0].startswith("### "):
            heading = _format_inline(html.escape(lines[0][4:].strip()))
            out.append(f"<h3>{heading}</h3>")
            continue
        if len(lines) == 1 and lines[0].startswith("## "):
            heading = _format_inline(html.escape(lines[0][3:].strip()))
            out.append(f"<h3>{heading}</h3>")
            continue

        # Group mixed heading/paragraph + bullet lists cleanly
        i = 0
        while i < len(lines):
            ln = lines[i]
            if ln.startswith("### "):
                out.append(f"<h3>{_format_inline(html.escape(ln[4:].strip()))}</h3>")
                i += 1
            elif ln.startswith("- ") or ln.startswith("• "):
                items = []
                while i < len(lines) and (lines[i].startswith("- ") or lines[i].startswith("• ")):
                    items.append(f"<li>{_format_inline(html.escape(lines[i][2:].strip()))}</li>")
                    i += 1
                out.append("<ul>" + "".join(items) + "</ul>")
            elif re.match(r"^\d+\.\s+", ln):
                items = []
                while i < len(lines) and re.match(r"^\d+\.\s+", lines[i]):
                    item_txt = re.sub(r"^\d+\.\s+", "", lines[i]).strip()
                    items.append(f"<li>{_format_inline(html.escape(item_txt))}</li>")
                    i += 1
                out.append("<ol>" + "".join(items) + "</ol>")
            else:
                para_lines = []
                while (
                    i < len(lines)
                    and not lines[i].startswith(("### ", "- ", "• "))
                    and not re.match(r"^\d+\.\s+", lines[i])
                ):
                    para_lines.append(_format_inline(html.escape(lines[i])))
                    i += 1
                out.append("<p>" + "<br>".join(para_lines) + "</p>")

    return "\n".join(out)


def render_chat_markdown(text: str, citations_by_id: dict[str, dict[str, Any]]) -> str:
    """Safely render LLM answer Markdown and hydrate [article_id] citations into links."""
    base_html = render_prose_html(text)

    def _replace_cite(match: re.Match[str]) -> str:
        aid = match.group(1)
        meta = citations_by_id.get(aid)
        if not meta:
            return match.group(0)
        issue_id = html.escape(str(meta.get("issue_id", "")))
        slug = html.escape(str(meta.get("slug", "")))
        month = html.escape(str(meta.get("month_label") or issue_id))
        mag_pages = html.escape(str(meta.get("mag_pages") or "—"))
        title = html.escape(str(meta.get("title_en") or aid))
        href = f"/editions/{issue_id}/{slug}"
        return f'<a class="cite-pill" href="{href}" title="{title}">{month} · p. {mag_pages}</a>'

    return _CITE_RE.sub(_replace_cite, base_html)

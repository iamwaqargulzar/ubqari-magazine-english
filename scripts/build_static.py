"""Save the whole site as plain files in _site/ for GitHub Pages.

Usage: .venv/bin/python scripts/build_static.py
GitHub runs this on every push to main (.github/workflows/publish.yml).

Follows every link from the home page, so a broken internal link stops the build.
Search and the Arabic filters run in the browser (app/static/static-site.js).
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from dataclasses import replace
from html import escape, unescape
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import load_settings  # noqa: E402
from app.db import NEED_PRESETS, KBStore  # noqa: E402
from app.main import FAQ, create_app  # noqa: E402

_LINK_RE = re.compile(r'(?:href|src|action)="(/[^"#]*)"')
_SECTION_RE = re.compile(r'(/editions/[\w-]+)\?section=(\w+)')
_CANONICAL_RE = re.compile(r'<link rel="canonical" href="([^"]+)"')
SITE_URL = "https://ubqari.iamwaqargulzar.com"


def search_index(store: KBStore) -> list[dict]:
    """One record per article, in the order the app lists them."""
    everything = 100_000
    needs: dict[str, list[str]] = {}
    for need in store.list_needs():
        for hit in store.search(need=need["key"], limit=everything)["items"]:
            needs.setdefault(hit["id"], []).append(need["key"])
    records = []
    for hit in store.search(limit=everything)["items"]:
        art = store.get_article_by_id(hit["id"])
        extra = [art["category"], *art["tags_list"]]
        for block in art["arabic_blocks"]:
            extra += [block["arabic"], block["arabic_corrected"], block["transliteration"]]
        for term in art["key_terms"]:
            extra += [term["term_en"], term["roman_ur"], term["urdu"]]
        records.append(
            {
                **{k: hit[k] for k in ("id", "issue_id", "month_label", "url", "title_en", "mag_pages", "summary_en", "category", "category_short", "arabic_count")},
                "pdf_page": next(iter(hit["pdf_pages_list"]), None),
                "has_scan": bool(hit["diagram_urls"]),
                "needs": needs.get(hit["id"], []),
                "titles": " ".join(filter(None, [art["title_roman_ur"], art["title_ur"]])),
                "body": art["body_en"],
                "extra": " ".join(filter(None, extra)),
            }
        )
    return records


def llms_txt(store: KBStore, title: str) -> str:
    """Plain-text guide to the site for AI assistants (llmstxt.org)."""
    lines = [
        f"# {title}",
        "",
        f"> {FAQ[0][1]} This site is an unofficial English translation; all rights in the original belong to Idara Ubqari.",
        "",
        "When citing, name the magazine, the month and the page, for example: Monthly Ubqari, December 2025, page 28. "
        "Remedies are traditional and are not medical advice. The Arabic is as printed; misprints are shown beside a corrected text.",
        "",
        f"- [About and common questions]({SITE_URL}/about)",
        f"- [Every Arabic text, with transliteration and meaning]({SITE_URL}/compendium)",
        *(f"- [{n['label']}: {n['subtitle']}]({SITE_URL}/topics/{n['key']})" for n in NEED_PRESETS),
    ]
    for issue in store.list_issues():
        lines += ["", f"## {issue['month_label']}, issue {issue['issue_number']}: {issue['theme_en']}", ""]
        for art in store.get_issue_articles(issue["issue_id"]):
            lines.append(f"- [{art['title_en']}]({SITE_URL}{art['url']}): {art['summary_en']}")
    return "\n".join(lines) + "\n"


def build_static(out: Path) -> int:
    cfg = replace(load_settings(), gemini_api_key="", openai_api_key="", site_url=SITE_URL, site_title="Ubqari Magazine in English")
    store = KBStore(cfg.db_path, cfg.issues_dir)
    client = TestClient(create_app(cfg))

    if out.exists():
        shutil.rmtree(out)

    def save(name: str, content: bytes) -> None:
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    listed: set[str] = set()  # pages that name themselves as the address to index
    folders = {"/", "/editions", *(i["url"] for i in store.list_issues())}
    todo = ["/", "/robots.txt", *(f"/api/editions/{i['issue_id']}/pages.json" for i in store.list_issues())]
    seen = set(todo)
    while todo:
        url = todo.pop()
        resp = client.get(url)
        if resp.status_code != 200:
            raise SystemExit(f"Broken link: {url} returned {resp.status_code}")
        name = url.strip("/")
        content = resp.content
        if resp.headers["content-type"].startswith("text/html"):
            for link in _LINK_RE.findall(resp.text):
                link = unescape(link)
                target = link if _SECTION_RE.match(link) else link.split("?")[0]
                if target not in seen:
                    seen.add(target)
                    todo.append(target)
            # Plain files cannot answer ?section=, so each section is its own page.
            content = _SECTION_RE.sub(r"\1/section-\2", resp.text)
            for folder in folders - {"/"}:  # GitHub serves folders with a slash; link there directly
                content = content.replace(f'"{folder}"', f'"{folder}/"').replace(f'"{SITE_URL}{folder}"', f'"{SITE_URL}{folder}/"')
            listed.update(_CANONICAL_RE.findall(content))
            content = content.encode()
            section = _SECTION_RE.match(url)
            if section:
                name = f"{section[1].strip('/')}/section-{section[2]}"
            name = f"{name}/index.html".lstrip("/") if url in folders else f"{name}.html"
        save(name, content)

    save("404.html", client.get("/editions/none").content)
    save("search-index.json", json.dumps(search_index(store), ensure_ascii=False, separators=(",", ":")).encode())
    urls = "".join(f"<url><loc>{escape(u)}</loc></url>\n" for u in sorted(listed))
    save("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'.encode())
    save("llms.txt", llms_txt(store, cfg.site_title).encode())
    return len(seen)


if __name__ == "__main__":
    target = REPO_ROOT / "_site"
    print(f"{build_static(target)} pages and files saved in {target}")

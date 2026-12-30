"""FastAPI web application for the edition-wise Ubqari Magazine Knowledge Base."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.chat import ChatService, RateLimitExceeded
from app.config import Settings, load_settings
from app.db import ARABIC_TYPE_LABELS, CATEGORY_LABELS, CATEGORY_SHORT, NEED_PRESETS, KBStore
from app.formatting import link_urls, render_prose_html, render_snippet_html

APP_DIR = Path(__file__).resolve().parent
_SAFE_SEGMENT_RE = re.compile(r"^[a-zA-Z0-9._-]+$")
_ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


# Shown on /about and repeated to search engines as FAQ data, so keep each answer complete on its own.
FAQ = [
    (
        "What is Ubqari magazine?",
        "Ubqari (ماہنامہ عبقری) is a monthly Urdu magazine from Lahore, Pakistan, edited by Hakim Muhammad Tariq Mahmood Majzoobi Chughtai, known as Sheikh-ul-Wazaif. It prints wazaif and duas, herbal remedies, readers' accounts and Islamic guidance.",
    ),
    (
        "Is this the official Ubqari website?",
        "No. This is an unofficial English translation. The original magazine is published by Idara Ubqari, which holds all rights to it. The official website is ubqari.org.",
    ),
    (
        "Which Ubqari issues can I read in English?",
        "",  # filled from the database
    ),
    (
        "How was the translation made?",
        "The pages were translated from scans of the printed Urdu magazine with the help of AI. The English has not been proofread line by line, so check anything important, such as an amount or a number of recitations, against the printed magazine.",
    ),
    (
        "Is the Arabic correct?",
        "The Arabic is kept as the magazine printed it. Where a misprint was found and checked against a source, the page shows the corrected text, the printed text and the source used.",
    ),
    (
        "Are the remedies medical advice?",
        "No. They are traditional remedies as the magazine printed them, and they have not been medically tested here. Speak to a doctor before trying one, and do not stop prescribed treatment.",
    ),
]
_SECTION_TITLES = {"all": "All Articles", "diagrams": "Naqsh and Original Scans", "margins": "Margin Notes"}


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    issue_id: str | None = None
    history: list[dict[str, str]] = Field(default_factory=list)


def _client_ip(request: Request) -> str:
    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip:
        return real_ip
    xff = request.headers.get("x-forwarded-for", "").strip()
    if xff:
        # Use rightmost proxy-appended IP so a spoofed leftmost header cannot bypass rate limits
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-1]
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()
    store = KBStore(cfg.db_path, cfg.issues_dir)
    chat_service = ChatService(store, cfg)

    app = FastAPI(title=cfg.site_title, docs_url=None, redoc_url=None)
    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")

    templates = Jinja2Templates(directory=str(APP_DIR / "templates"))
    templates.env.filters["prose_html"] = render_prose_html
    templates.env.filters["link_urls"] = link_urls
    templates.env.filters["snippet_html"] = render_snippet_html

    def base_ctx(request: Request, **extra: Any) -> dict[str, Any]:
        issues = store.list_issues()
        ctx = {
            "request": request,
            "site_title": cfg.site_title,
            "site_url": cfg.site_url,
            "all_issues": issues,
            "ai_enabled": bool(cfg.active_ai_provider()),
            "ai_provider": cfg.active_ai_provider(),
            "category_labels": CATEGORY_LABELS,
            "category_short": CATEGORY_SHORT,
            "arabic_type_labels": ARABIC_TYPE_LABELS,
        }
        ctx.update(extra)
        return ctx

    @app.get("/robots.txt", response_class=PlainTextResponse)
    def robots_txt() -> str:
        if cfg.site_url:
            return f"User-agent: *\nAllow: /\n\nSitemap: {cfg.site_url}/sitemap.xml\n"
        return "User-agent: *\nDisallow: /\n"

    @app.get("/health")
    def health() -> dict[str, Any]:
        stats = store.health_stats()
        provider = cfg.active_ai_provider()
        return {
            "status": "ok",
            "issues": stats["issues"],
            "articles": stats["articles"],
            "arabic_blocks": stats["arabic_blocks"],
            "ai_enabled": bool(provider),
            "ai_provider": provider,
        }

    @app.get("/diagrams/{issue_id}/{filename}")
    def serve_diagram(issue_id: str, filename: str) -> FileResponse:
        if (
            not _SAFE_SEGMENT_RE.match(issue_id)
            or not _SAFE_SEGMENT_RE.match(filename)
            or ".." in issue_id
            or ".." in filename
        ):
            raise HTTPException(status_code=400, detail="Invalid path")
        base = (cfg.issues_dir / issue_id / "diagram_pages").resolve()
        target = (base / filename).resolve()
        try:
            target.relative_to(base)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid path")
        if not target.is_file() or target.suffix.lower() not in _ALLOWED_IMAGE_EXTS:
            raise HTTPException(status_code=404, detail="Diagram not found")
        return FileResponse(target, headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/issues-media/{issue_id}/{filename}")
    def serve_issue_media(issue_id: str, filename: str) -> FileResponse:
        if (
            not _SAFE_SEGMENT_RE.match(issue_id)
            or not _SAFE_SEGMENT_RE.match(filename)
            or ".." in issue_id
            or ".." in filename
        ):
            raise HTTPException(status_code=400, detail="Invalid path")
        issue = store.get_issue(issue_id)
        if not issue or issue.get("cover_image") != filename:
            raise HTTPException(status_code=404, detail="Media not found")
        base = (cfg.issues_dir / issue_id).resolve()
        target = (base / filename).resolve()
        try:
            target.relative_to(base)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid path")
        if not target.is_file() or target.suffix.lower() not in _ALLOWED_IMAGE_EXTS:
            raise HTTPException(status_code=404, detail="Media not found")
        return FileResponse(target, headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        issues = store.list_issues()
        latest = issues[0] if issues else None
        featured = store.get_featured_articles(latest["issue_id"]) if latest else {}
        needs = store.list_needs()
        return templates.TemplateResponse(
            request,
            "home.html",
            base_ctx(
                request,
                page_title=f"{cfg.site_title}: Wazaif, Duas and Remedies" if cfg.site_url else cfg.site_title,
                about_answer=FAQ[0][1],
                og_description="Read Monthly Ubqari magazine in English: wazaif and duas with the original Arabic, herbal remedies and readers' accounts, translated page by page.",
                active_nav="home",
                latest_issue=latest,
                featured=featured,
                needs=needs,
                name_verse=next(iter(store.list_compendium(query="عبقري حسان")), None),
            ),
        )

    @app.get("/editions", response_class=HTMLResponse)
    def editions_list(request: Request) -> HTMLResponse:
        issues = store.list_issues()
        return templates.TemplateResponse(
            request,
            "editions.html",
            base_ctx(
                request,
                page_title=f"Editions Shelf — {cfg.site_title}",
                og_description="Browse every monthly edition of Ubqari Magazine translated into English with verbatim Arabic wazaif and Naqsh scans.",
                active_nav="editions",
                issues=issues,
            ),
        )

    @app.get("/editions/{issue_id}", response_class=HTMLResponse)
    def edition_view(
        request: Request,
        issue_id: str,
        section: str = Query(default="highlights"),
    ) -> HTMLResponse:
        issue = store.get_issue(issue_id)
        if not issue:
            return templates.TemplateResponse(
                request,
                "404.html",
                base_ctx(request, not_found=True, page_title="Edition Not Found", message=f"Edition '{issue_id}' was not found."),
                status_code=404,
            )

        categories = store.get_issue_categories(issue_id)
        featured = store.get_featured_articles(issue_id)
        margin_notes = store.get_issue_margin_notes(issue_id)

        valid_cats = {c["key"] for c in categories}
        if section == "diagrams":
            articles = store.get_issue_articles(issue_id, diagrams_only=True)
        elif section == "all":
            articles = store.get_issue_articles(issue_id)
        elif section == "margins":
            articles = []
        elif section in valid_cats:
            articles = store.get_issue_articles(issue_id, category=section)
        else:
            section = "highlights"
            articles = store.get_issue_articles(issue_id)
        section_title = _SECTION_TITLES.get(section) or (CATEGORY_LABELS[section] if section in valid_cats else "")

        return templates.TemplateResponse(
            request,
            "issue.html",
            base_ctx(
                request,
                page_title=f"{section_title + ', ' if section_title else ''}Ubqari {issue['month_label']} (Issue #{issue['issue_number']}) — {cfg.site_title}",
                canonical_path=f"{issue['url']}/section-{section}" if section_title else issue["url"],
                og_description=(f"{section_title} from " if section_title else "") + f"Ubqari Magazine {issue['month_label']} — {issue['theme_en']}. {issue['article_count']} articles, {issue['arabic_count']} verbatim Arabic texts.",
                active_nav="editions",
                issue=issue,
                categories=categories,
                featured=featured,
                articles=articles,
                margin_notes=margin_notes,
                active_section=section,
            ),
        )

    @app.get("/editions/{issue_id}/read", response_class=HTMLResponse)
    def edition_reader(
        request: Request,
        issue_id: str,
        p: int = Query(default=1, ge=1),
    ) -> HTMLResponse:
        issue = store.get_issue(issue_id)
        if not issue:
            return templates.TemplateResponse(
                request,
                "404.html",
                base_ctx(request, not_found=True, page_title="Edition Not Found", message=f"Edition '{issue_id}' was not found."),
                status_code=404,
            )
        categories = store.get_issue_categories(issue_id)
        featured = store.get_featured_articles(issue_id)
        return templates.TemplateResponse(
            request,
            "reader.html",
            base_ctx(
                request,
                page_title=f"Read {issue['month_label']} (Issue #{issue['issue_number']}) — {cfg.site_title}",
                og_title=f"Ubqari Magazine — {issue['month_label']} ({issue['theme_en']})",
                og_description=f"Open the interactive two-page spread edition of Monthly Ubqari {issue['month_label']} — {issue['theme_en']}.",
                active_nav="reader",
                canonical_path=issue["url"],  # the contents page is the one to list
                issue=issue,
                categories=categories,
                highlights=featured.get("highlights") or [],
                initial_page=min(p, int(issue.get("pdf_pages") or 1)),
            ),
        )

    @app.get("/article/{article_id}")
    def article_redirect(article_id: str) -> RedirectResponse:
        art = store.get_article_by_id(article_id)
        if not art:
            raise HTTPException(status_code=404, detail="Article not found")
        return RedirectResponse(url=art["url"], status_code=307)

    @app.get("/editions/{issue_id}/{slug}", response_class=HTMLResponse)
    def article_view(request: Request, issue_id: str, slug: str) -> HTMLResponse:
        art = store.get_article_by_slug(issue_id, slug)
        if not art:
            return templates.TemplateResponse(
                request,
                "404.html",
                base_ctx(request, not_found=True, page_title="Article Not Found", message="This magazine article could not be found."),
                status_code=404,
            )
        issue = art["issue"]
        desc = art.get("summary_en") or (art.get("body_en") or "")[:200]
        return templates.TemplateResponse(
            request,
            "article.html",
            base_ctx(
                request,
                page_title=f"{art['title_en']} — Ubqari {issue['month_label']}",
                og_title=art["title_en"],
                og_description=f"{desc} (Ubqari {issue['month_label']}, page {art['mag_pages']})",
                active_nav="editions",
                article=art,
                issue=issue,
            ),
        )

    @app.get("/topics/{key}", response_class=HTMLResponse)
    def topic_page(request: Request, key: str) -> HTMLResponse:
        need = next((n for n in NEED_PRESETS if n["key"] == key), None)
        if not need:
            raise HTTPException(status_code=404, detail="Topic not found")
        found = store.search(need=key, limit=100_000)
        rows = [{**item, "raw_snippet": ""} for item in found["items"]]  # show summaries, not search snippets
        intro = f"{need['subtitle']}. {len(rows)} articles from Monthly Ubqari magazine in English, with the Arabic as printed."
        return templates.TemplateResponse(
            request,
            "topic.html",
            base_ctx(
                request,
                page_title=f"{need['label']}: Articles from Ubqari Magazine in English",
                og_description=intro,
                active_nav="topic",
                need=need,
                intro=intro,
                rows=rows,
            ),
        )

    @app.get("/search", response_class=HTMLResponse)
    def search_page(
        request: Request,
        q: str = Query(default=""),
        issue: str = Query(default=""),
        category: str = Query(default=""),
        need: str = Query(default=""),
        page: int = Query(default=1, ge=1),
    ) -> HTMLResponse:
        limit = 20
        offset = (page - 1) * limit
        results = store.search(
            query=q,
            issue_id=issue or None,
            category=category or None,
            need=need or None,
            limit=limit,
            offset=offset,
        )
        total_pages = max(1, (results["total"] + limit - 1) // limit)
        needs = store.list_needs(issue_id=issue or None)
        return templates.TemplateResponse(
            request,
            "search.html",
            base_ctx(
                request,
                page_title=(f"Search: {q} — {cfg.site_title}" if q else f"Search & Browse by Need — {cfg.site_title}"),
                og_description="Search across all Ubqari Magazine editions in English, Arabic, Transliteration, and Roman Urdu.",
                active_nav="search",
                results=results,
                needs=needs,
                page=page,
                total_pages=total_pages,
            ),
        )

    @app.get("/compendium", response_class=HTMLResponse)
    def compendium_page(
        request: Request,
        q: str = Query(default=""),
        type: str = Query(default=""),
        issue: str = Query(default=""),
    ) -> HTMLResponse:
        items = store.list_compendium(query=q, block_type=type or None, issue_id=issue or None)
        all_items = store.list_compendium(issue_id=issue or None)
        type_counts: dict[str, int] = {}
        for it in all_items:
            t = it["type"]
            type_counts[t] = type_counts.get(t, 0) + 1
        return templates.TemplateResponse(
            request,
            "compendium.html",
            base_ctx(
                request,
                page_title=f"Arabic Compendium — {cfg.site_title}",
                og_description="Verbatim Qur'anic verses, duas, wazaif, Asma-ul-Husna, and Durood preserved with diacritics and transliteration.",
                active_nav="compendium",
                items=items,
                total_all=len(all_items),
                type_counts=type_counts,
                q=q,
                active_type=type,
                active_issue=issue,
            ),
        )

    @app.get("/about", response_class=HTMLResponse)
    def about_page(request: Request) -> HTMLResponse:
        months = ", ".join(i["month_label"] for i in store.list_issues())
        faq = [(q, a or f"These issues are complete, from cover to cover: {months}. More are being added.") for q, a in FAQ]
        return templates.TemplateResponse(
            request,
            "about.html",
            base_ctx(
                request,
                page_title=f"About — {cfg.site_title}",
                og_description="What Ubqari magazine is, who publishes it, and how this unofficial English translation was made and checked.",
                active_nav="about",
                faq=faq,
            ),
        )

    @app.get("/saved", response_class=HTMLResponse)
    def saved_page(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "saved.html",
            base_ctx(
                request,
                page_title=f"My Saved Library — {cfg.site_title}",
                og_description="Your bookmarked wazaif, duas, and herbal remedies saved privately on this device.",
                active_nav="saved",
            ),
        )

    @app.get("/ask", response_class=HTMLResponse)
    def ask_page(request: Request, q: str = Query(default="")) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "ask.html",
            base_ctx(
                request,
                page_title=f"Ask Ubqari AI — {cfg.site_title}",
                og_description="Ask questions about remedies, wazaif, and guidance across Ubqari Magazine editions with verified citations and verbatim Arabic.",
                active_nav="ask",
                initial_query=q,
            ),
        )

    # ---------------- JSON APIs ----------------

    @app.get("/api/editions/{issue_id}/pages.json")
    def api_edition_pages(issue_id: str) -> dict[str, Any]:
        issue = store.get_issue(issue_id)
        if not issue:
            raise HTTPException(status_code=404, detail="Edition not found")
        pages = store.get_issue_pages(issue_id)
        return {"issue": issue, "pages": pages}

    @app.get("/api/search")
    def api_search(
        q: str = Query(default=""),
        issue: str = Query(default=""),
        category: str = Query(default=""),
        need: str = Query(default=""),
        limit: int = Query(default=20, ge=1, le=50),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        return store.search(
            query=q,
            issue_id=issue or None,
            category=category or None,
            need=need or None,
            limit=limit,
            offset=offset,
        )

    @app.get("/api/articles/batch")
    def api_articles_batch(ids: str = Query(default="")) -> dict[str, Any]:
        id_list = [x.strip() for x in ids.split(",") if x.strip()]
        return {"items": store.get_articles_by_ids(id_list)}

    @app.get("/api/articles/{article_id}")
    def api_article(article_id: str) -> dict[str, Any]:
        art = store.get_article_by_id(article_id)
        if not art:
            raise HTTPException(status_code=404, detail="Article not found")
        return art

    @app.get("/api/compendium")
    def api_compendium(
        q: str = Query(default=""),
        type: str = Query(default=""),
        issue: str = Query(default=""),
    ) -> dict[str, Any]:
        items = store.list_compendium(query=q, block_type=type or None, issue_id=issue or None)
        return {"total": len(items), "items": items}

    @app.post("/api/chat")
    async def api_chat(request: Request, body: ChatRequest) -> JSONResponse:
        if not body.question.strip():
            raise HTTPException(status_code=422, detail="Question cannot be empty.")
        try:
            result = await chat_service.ask(
                question=body.question,
                issue_id=body.issue_id or None,
                history=body.history,
                client_ip=_client_ip(request),
            )
            return JSONResponse(result)
        except RateLimitExceeded as exc:
            return JSONResponse(
                {"detail": str(exc), "rate_limited": True},
                status_code=429,
            )

    return app


app = create_app()

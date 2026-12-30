# Ubqari Magazine Knowledge Base — Editorial Web App & AI Q&A Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a warm, edition-wise magazine-style web application with cross-edition FTS5 search, inline Naqsh scan viewer, Arabic Compendium, and a grounded AI Q&A assistant ready for one-click Coolify deployment.

**Architecture:** Migrate November 2025 source batches and diagram scans into an edition-wise `issues/<YYYY-MM>/` structure compiled by `scripts/build_kb.py` into a multi-edition SQLite + FTS5 database (`kb/ubqari_kb.sqlite`). Serve server-rendered editorial Jinja2 pages and JSON APIs (including grounded `/api/chat` supporting Gemini or OpenAI REST APIs) from a single Python 3.12 FastAPI container with zero Node build step and zero external database containers.

**Tech Stack:** Python 3.12, FastAPI, Uvicorn, Jinja2, SQLite3 (FTS5), HTTPX, Vanilla JS + Editorial CSS (`Fraunces`, `Plus Jakarta Sans`, `Amiri`, `Noto Nastaliq Urdu`), Pytest, Docker (Coolify).

**Spec:** `docs/superpowers/specs/2026-12-29-ubqari-magazine-kb-design.md`

## Global Constraints

- Open private link (no login wall); every HTML page includes `<meta name="robots" content="noindex, nofollow">` and `/robots.txt` serves `User-agent: *\nDisallow: /`.
- Verbatim Arabic texts with diacritics (*tashkeel*) live in `arabic_blocks` and are always rendered directly from SQLite—never re-typed or hallucinated by the LLM.
- Search must match Arabic queries with or without *tashkeel* via Python-side normalization in `kb_fts` (verified: SQLite `unicode61 remove_diacritics 2` does not strip Arabic harakat).
- No hardcoded `/home/antigravity/ubqari-kb` paths anywhere; all paths resolve relative to the repository root or env config.
- Graceful degradation: browsing, search, compendium, diagrams, and saved library must work 100% with no LLM API key configured.
- All herbal (`herbal_remedy`) and veterinary (`veterinary_remedy`) content displays a gentle medical disclaimer banner in both article view and AI Q&A responses.
- Python packages managed via `uv` locally (`.venv/`) and installed from `requirements.txt` in `Dockerfile` (`python:3.12-slim`).

## Review Focus

1. **Diacritic-insensitive Arabic & FTS5 special-character queries:** Unvoweled Arabic (`يا قهار`), hyphens (`ayat-ul-kursi`), unmatched quotes (`"cough`), and FTS operators (`AND OR *`) must never raise `sqlite3.OperationalError` and must find matching diacritized Arabic (`يَا قَهَّارُ`). *(Pinned in Task 1 & Task 2 tests.)*
2. **Multi-edition slug uniqueness & missing diagram files:** Two editions sharing the same article slug must resolve cleanly by `(issue_id, slug)`, and an article flagged `has_visual_diagram=True` whose `pdf_pages` includes a page with no scan in `diagram_pages/` must only expose verified existing image filenames. *(Pinned in Task 1 tests.)*
3. **XSS safety in article prose, snippets, and LLM output:** Raw HTML tags (`<script>`, `<img onerror=...>`) inside text or LLM responses must be strictly escaped before citation/markdown HTML rendering. *(Pinned in Task 2 tests.)*
4. **AI Q&A fallback, upstream failure, and `X-Forwarded-For` rate limiting:** Missing API key, upstream 500/timeout, or exceeding `CHAT_RATE_LIMIT_PER_MIN` behind Coolify/Traefik must return clean structured JSON or HTTP 429 without crashing. *(Pinned in Task 3 & Task 4 tests.)*
5. **Invalid routes, empty queries, and path traversal on `/diagrams/`:** Unknown edition/slug returns clean HTML 404, empty `/search` renders gracefully without error, `/api/articles/batch` ignores invalid IDs, and `/diagrams/2025-11/../../etc/passwd` is rejected with 400/404. *(Pinned in Task 4 tests.)*

---

### Task 1: Multi-Edition Data Migration, Arabic Normalization & Compiler

**Files:**
- Create: `requirements.txt`, `requirements-dev.txt`, `app/__init__.py`, `app/text_norm.py`, `issues/2025-11/issue.json`, `tests/test_build_kb.py`
- Move: `extracted/` -> `issues/2025-11/extracted/`, `kb/diagram_pages/` -> `issues/2025-11/diagram_pages/`
- Modify: `.gitignore`, `scripts/build_kb.py`, `scripts/search_kb.py`

**Interfaces:**
- Produces:
  - `app/text_norm.py`: `normalize_arabic(text: str) -> str` (strips Arabic harakat/tashkeel U+064B–U+065F, U+0670, tatweel U+0640; normalizes alef variants `أإآٱ` -> `ا`, alef maksura `ى` -> `ي`, taa marbuta `ة` -> `ه`, Urdu yeh `ی` -> `ي`, Urdu kaf `ک` -> `ك`).
  - `scripts/build_kb.py`: `build_all(base_dir: Path | None = None) -> dict` compiling every `issues/<issue_id>/issue.json` into `kb/ubqari_kb.sqlite` (`issues`, `articles`, `arabic_blocks`, `key_terms`, `margin_notes`, `kb_fts`) plus Markdown vault exports (`kb/INDEX.md`, `kb/arabic_compendium.md`, `kb/margin_notes.md`, `kb/articles/`).
  - `scripts/search_kb.py`: repo-relative CLI FTS5 search supporting `--issue`, `--category`, `--limit`, `--raw` and diacritic-insensitive Arabic queries.

- [ ] **Step 1: Set up Python environment & dependency manifests**

Create `requirements.txt` (`fastapi>=0.115,<1`, `uvicorn[standard]>=0.32,<1`, `jinja2>=3.1,<4`, `httpx>=0.27,<1`), `requirements-dev.txt` (`-r requirements.txt`, `pytest>=8.3,<9`), update `.gitignore` to add `!.env.example` and `.pytest_cache/`, and create `.venv` with `uv venv --python 3.12 && uv pip install -r requirements-dev.txt`.

- [ ] **Step 2: Migrate November 2025 source files into `issues/2025-11/`**

Move `extracted/` to `issues/2025-11/extracted/`, move `kb/diagram_pages/` to `issues/2025-11/diagram_pages/`, and create `issues/2025-11/issue.json` containing:
`issue_id="2025-11"`, `id_prefix="nov2025"`, `issue_number=234`, `volume=20`, `number=5`, `month_label="November 2025"`, `sort_date="2025-11-01"`, `hijri="Jumada al-Awwal / Jumada al-Thani 1447 AH"`, `theme_en="Special Issue on Jinn"`, `theme_ur="جنات کا خاص نمبر"`, `source_url="https://www.ubqari.org/magazine/ubqari-magazine-november-2025"`, `pdf_pages=68`, `cover_image=null`, `cross_batch_continuations=["p41_e01"]`.

- [ ] **Step 3: Write failing tests in `tests/test_build_kb.py`**

```python
def test_normalize_arabic_strips_tashkeel_and_normalizes_variants():
    from app.text_norm import normalize_arabic
    assert normalize_arabic("يَا قَهَّارُ") == normalize_arabic("يا قهار")
    assert normalize_arabic("إِيَّاكَ نَعْبُدُ") == normalize_arabic("اياك نعبد")

def test_build_all_supports_multiple_editions_duplicate_slugs_and_verified_diagrams(tmp_path):
    # Creates two synthetic issues (2025-11 and 2025-12) with identical article titles/slugs,
    # one diacritized Arabic block, one margin note, and one diagram article spanning pdf_pages [19, 20]
    # where only page_19.jpg exists in diagram_pages/.
    from scripts.build_kb import build_all
    stats = build_all(base_dir=tmp_path)
    assert stats["issues"] == 2
    assert stats["articles"] == 2
    # Verify sqlite contains both issues, diagram_images_json == '["page_19.jpg"]' (not page_20.jpg),
    # verbatim Arabic preserved in arabic_blocks, and normalized Arabic indexed in kb_fts.

def test_build_all_on_real_repo_compiles_november_2025():
    from scripts.build_kb import build_all
    stats = build_all()
    assert stats["issues"] >= 1
    assert stats["articles"] >= 230
    assert stats["diagram_articles"] >= 13
    assert stats["margin_notes"] >= 59
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `.venv/bin/pytest tests/test_build_kb.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'app.text_norm'`).

- [ ] **Step 5: Implement `app/text_norm.py`, refactor `scripts/build_kb.py` and `scripts/search_kb.py`**

- Implement `normalize_arabic(text: str) -> str` in `app/text_norm.py`.
- Refactor `scripts/build_kb.py` to resolve `BASE_DIR = Path(__file__).resolve().parent.parent`, discover all `issues/*/issue.json` sorted by `sort_date DESC`, stitch per-issue articles, verify `diagram_pages/page_{pp:02d}.jpg` existence into `diagram_images_json`, populate `issues`, `articles`, `arabic_blocks`, `key_terms`, `margin_notes`, and `kb_fts` (storing original + `normalize_arabic(...)` text in `kb_fts` for `title_ur`, `arabic_text`, and `terms`), and regenerate `kb/INDEX.md`, `kb/arabic_compendium.md`, `kb/margin_notes.md`, and `kb/articles/`.
- Refactor `scripts/search_kb.py` to use `Path(__file__).resolve().parent.parent / "kb" / "ubqari_kb.sqlite"`, normalize Arabic queries with `normalize_arabic`, and accept optional `--issue`.

- [ ] **Step 6: Run compiler and tests to verify pass**

Run: `.venv/bin/python scripts/build_kb.py && .venv/bin/pytest tests/test_build_kb.py -v && .venv/bin/python scripts/search_kb.py "يا قهار" -n 3`
Expected: `BUILD COMPLETE!`, all tests PASS, and CLI search returns matches for unvoweled `يا قهار`.

- [ ] **Step 7: Commit**

```bash
git add requirements.txt requirements-dev.txt .gitignore app/__init__.py app/text_norm.py issues/2025-11 scripts/build_kb.py scripts/search_kb.py kb/ tests/test_build_kb.py
git commit -m "feat: migrate to multi-edition layout and diacritic-insensitive SQLite FTS5 compiler"
```

---

### Task 2: Config, Read-Only Database Store, Browse-by-Need & Safe Formatting

**Files:**
- Create: `app/config.py`, `app/db.py`, `app/formatting.py`, `tests/test_db.py`

**Interfaces:**
- Consumes: `kb/ubqari_kb.sqlite` schema from Task 1, `app.text_norm.normalize_arabic`.
- Produces:
  - `app/config.py`: `Settings` dataclass (`base_dir`, `db_path`, `issues_dir`, `port`, `ai_provider`, `gemini_api_key`, `openai_api_key`, `openai_base_url`, `ai_model`, `chat_rate_limit_per_min`, `site_title`), `load_settings() -> Settings`.
  - `app/db.py`:
    - `CATEGORY_LABELS: dict[str, str]`
    - `NEED_PRESETS: list[dict]` (8 family-need presets: `protection`, `healing`, `diabetes`, `rizq`, `marriage`, `durood`, `naqsh`, `dreams`)
    - `KBStore(db_path: Path, issues_dir: Path)` with methods:
      - `health_stats() -> dict`
      - `list_issues() -> list[dict]`
      - `get_issue(issue_id: str) -> dict | None`
      - `get_issue_articles(issue_id: str, category: str | None = None, diagrams_only: bool = False) -> list[dict]`
      - `get_issue_margin_notes(issue_id: str) -> list[dict]`
      - `get_featured_articles(issue_id: str) -> dict` (editorial, top wazaif, herbal remedies, spiritual accounts)
      - `get_article_by_slug(issue_id: str, slug: str) -> dict | None` (includes `issue`, `arabic_blocks`, `key_terms`, `diagram_urls`, `prev_article`, `next_article`)
      - `get_article_by_id(article_id: str) -> dict | None`
      - `get_articles_by_ids(article_ids: list[str]) -> list[dict]`
      - `list_needs() -> list[dict]` (each preset enriched with `count`)
      - `search(query: str = "", issue_id: str | None = None, category: str | None = None, need: str | None = None, limit: int = 20, offset: int = 0) -> dict` (returns `{total, items, query, issue_id, category, need}`)
      - `list_compendium(query: str = "", block_type: str | None = None, issue_id: str | None = None) -> list[dict]`
  - `app/formatting.py`:
    - `render_prose_html(text: str) -> str` (XSS-safe paragraph, subheading, and bullet-list rendering)
    - `render_chat_markdown(text: str, citations_by_id: dict[str, dict]) -> str` (XSS-safe bold/italic/bullets + replaces `[article_id]` with clickable `<a class="cite-pill" href="/editions/...">` links).

- [ ] **Step 1: Write failing tests in `tests/test_db.py`**

```python
def test_search_matches_english_roman_urdu_and_unvoweled_arabic(store):
    res_ar = store.search("يا قهار")
    assert res_ar["total"] >= 1
    res_en = store.search("chronic cough")
    assert res_en["total"] >= 1
    res_ru = store.search("ajwain")
    assert res_ru["total"] >= 1

def test_search_handles_fts5_special_characters_without_error(store):
    for q in ['"cough', 'ayat-ul-kursi', 'AND OR NOT * ()', '   ']:
        res = store.search(q)
        assert "items" in res and isinstance(res["items"], list)

def test_get_article_by_slug_includes_neighbors_and_verified_diagram_urls(store):
    art = store.get_article_by_slug("2025-11", "051-a-gift-from-the-jinn-for-difficulties-and-problems-tried-and-tes")
    assert art is not None
    assert art["diagram_urls"] == ["/diagrams/2025-11/page_19.jpg"]
    assert art["prev_article"]["article_num"] == 50
    assert art["next_article"]["article_num"] == 52
    assert len(art["arabic_blocks"]) == 1

def test_needs_and_compendium_return_expected_data(store):
    needs = store.list_needs()
    assert len(needs) == 8
    assert all(n["count"] > 0 for n in needs)
    comp = store.list_compendium(block_type="quran_verse")
    assert len(comp) >= 25

def test_formatting_escapes_raw_html_and_hydrates_citations():
    from app.formatting import render_prose_html, render_chat_markdown
    safe = render_prose_html('<script>alert(1)</script>\n\n- Item <b>one</b>')
    assert "<script>" not in safe and "&lt;script&gt;" in safe
    chat_html = render_chat_markdown(
        'Try <img src=x onerror=alert(1)> remedy [nov2025_011].',
        {"nov2025_011": {"issue_id": "2025-11", "slug": "011-test", "month_label": "November 2025", "mag_pages": "4", "title_en": "Cold Remedy"}},
    )
    assert "<img" not in chat_html
    assert 'href="/editions/2025-11/011-test"' in chat_html
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest tests/test_db.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'app.db'`).

- [ ] **Step 3: Implement `app/config.py`, `app/db.py`, and `app/formatting.py`**

- `app/config.py`: load env vars with defaults matching Section 7 of the spec; `active_ai_provider()` returns `"gemini"`, `"openai"`, or `None` based on `ai_provider` and available keys.
- `app/db.py`: open SQLite connections in read-only URI mode (`mode=ro`) per query or lightweight connection helper; sanitize FTS5 queries by tokenizing, normalizing Arabic, stripping/quoting FTS operators so invalid syntax never throws; support `AND` query first and fall back to `OR` when multi-word queries return 0 results; map `need` presets via curated tag/category/FTS rules.
- `app/formatting.py`: escape all raw HTML via `html.escape` first, then convert blank-line paragraphs, `- ` bullet lists, `### ` headings, `**bold**`, and `[article_id]` citation markers into clean safe HTML.

- [ ] **Step 4: Run tests to verify pass**

Run: `.venv/bin/pytest tests/test_db.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/config.py app/db.py app/formatting.py tests/test_db.py
git commit -m "feat: add config, SQLite FTS5 store, browse-by-need, and XSS-safe formatters"
```

---

### Task 3: Grounded AI Q&A Service & Sliding-Window Rate Limiter

**Files:**
- Create: `app/chat.py`, `tests/test_chat.py`

**Interfaces:**
- Consumes: `app.config.Settings`, `app.db.KBStore`, `app.formatting.render_chat_markdown`.
- Produces:
  - `app/chat.py`:
    - `RateLimitExceeded(Exception)`
    - `RateLimiter(max_per_minute: int)` with `allow(client_ip: str, now: float | None = None) -> bool`
    - `expand_query(question: str) -> str`
    - `ChatService(store: KBStore, settings: Settings, http_client: httpx.AsyncClient | None = None)` with:
      - `async def ask(question: str, issue_id: str | None = None, history: list[dict] | None = None, client_ip: str = "127.0.0.1") -> dict`
      - Returns `{ai_enabled: bool, provider: str | None, answer_md: str, answer_html: str, citations: list[dict], verbatim_arabic: list[dict], has_medical_content: bool, fallback_notice: str | None}`.

- [ ] **Step 1: Write failing tests in `tests/test_chat.py`**

```python
def test_expand_query_strips_stopwords_and_adds_bilingual_synonyms():
    from app.chat import expand_query
    q = expand_query("Please tell me any totka for sugar and khansi")
    assert "diabetes" in q and "cough" in q
    assert "please" not in q.split()

def test_rate_limiter_enforces_sliding_window():
    from app.chat import RateLimiter
    rl = RateLimiter(max_per_minute=2)
    assert rl.allow("1.2.3.4", now=100.0) is True
    assert rl.allow("1.2.3.4", now=110.0) is True
    assert rl.allow("1.2.3.4", now=120.0) is False
    assert rl.allow("1.2.3.4", now=161.0) is True

def test_chat_degrades_gracefully_without_api_key(store, settings_no_key):
    # Calls asyncio.run(service.ask("remedy for stubborn winter cold"))
    # Asserts ai_enabled is False, len(citations) >= 1, has_medical_content is True,
    # and verbatim_arabic contains exact Arabic block from SQLite (هُوَ الشَّافِي).

def test_chat_gemini_and_openai_grounding_attaches_verbatim_arabic_from_sqlite(store):
    # Uses httpx.MockTransport returning a response citing [nov2025_051] without Arabic text.
    # Verifies Gemini path and OpenAI path both return ai_enabled=True, hydrated citation link in answer_html,
    # and verbatim_arabic populated directly from SQLite for nov2025_051.

def test_chat_handles_upstream_error_gracefully_and_enforces_rate_limit(store):
    # MockTransport returning HTTP 500 -> returns ai_enabled=False + fallback_notice + matching citations (no crash).
    # Exceeding max_per_minute -> raises RateLimitExceeded.
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest tests/test_chat.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'app.chat'`).

- [ ] **Step 3: Implement `app/chat.py`**

- Bilingual stopword stripper + domain synonym map (`sugar`↔`diabetes`, `jadu`↔`magic sorcery sihr`, `rizq`↔`sustenance wealth livelihood`, `shadi`↔`marriage`, `aulad`↔`infertility childless`, `khansi`↔`cough`, `dama`↔`asthma`, `nazar`↔`evil eye`, `kharish`↔`itching`, `sardi`↔`cold`, `bukhar`↔`fever`, `motapa`↔`obesity belly`).
- Retrieve top 6 matching articles via `KBStore.search(...)` using expanded query (plus original normalized query), fetch full details (`arabic_blocks`, `key_terms`, `diagram_urls`).
- Build grounded system prompt forbidding LLM from inventing remedies or re-typing Arabic script, instructing `[article_id]` citations.
- Call Gemini (`https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`) or OpenAI-compatible (`{base_url}/chat/completions`) via `httpx.AsyncClient(timeout=25.0)` capping history to last 4 turns and question to 500 chars.
- Extract cited `[article_id]` markers (falling back to top 3 retrieved articles if none explicitly bracketed), attach deduplicated verbatim `arabic_blocks` from SQLite, set `has_medical_content` if any cited article is `herbal_remedy` or `veterinary_remedy`, and render `answer_html` via `render_chat_markdown`.

- [ ] **Step 4: Run tests to verify pass**

Run: `.venv/bin/pytest tests/test_chat.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/chat.py tests/test_chat.py
git commit -m "feat: add grounded AI Q&A service with verbatim Arabic guardrails and rate limiting"
```

---

### Task 4: FastAPI App, Editorial Magazine Templates & Interactive Client Assets

**Files:**
- Create: `app/main.py`, `app/static/styles.css`, `app/static/app.js`, `app/templates/base.html`, `app/templates/home.html`, `app/templates/editions.html`, `app/templates/issue.html`, `app/templates/article.html`, `app/templates/search.html`, `app/templates/compendium.html`, `app/templates/ask.html`, `app/templates/saved.html`, `app/templates/404.html`, `tests/test_web.py`

**Interfaces:**
- Consumes: `app.config`, `app.db.KBStore`, `app.chat.ChatService`, `app.chat.RateLimitExceeded`, `app.formatting.render_prose_html`.
- Produces:
  - `app/main.py`: `create_app(settings: Settings | None = None) -> FastAPI`, module-level `app = create_app()`.
  - HTML routes: `GET /`, `/editions`, `/editions/{issue_id}`, `/editions/{issue_id}/{slug}`, `/article/{article_id}` (307/302 redirect to canonical `/editions/{issue_id}/{slug}`), `/search`, `/compendium`, `/saved`, `/ask`, `/robots.txt`, `/health`.
  - Media route: `GET /diagrams/{issue_id}/{filename}` (validates safe filename & resolved path stays inside `issues/{issue_id}/diagram_pages/`).
  - JSON APIs: `GET /api/search`, `GET /api/articles/batch?ids=...`, `GET /api/articles/{article_id}`, `GET /api/compendium`, `POST /api/chat` (respects `X-Forwarded-For`, returns HTTP 429 on `RateLimitExceeded`, HTTP 422 on empty/oversized question).

- [ ] **Step 1: Write failing tests in `tests/test_web.py`**

```python
def test_core_html_pages_render_with_noindex_and_opengraph(client):
    for path in ["/", "/editions", "/editions/2025-11", "/search", "/compendium", "/saved", "/ask"]:
        r = client.get(path)
        assert r.status_code == 200
        assert 'content="noindex, nofollow"' in r.text
    r_art = client.get("/editions/2025-11/051-a-gift-from-the-jinn-for-difficulties-and-problems-tried-and-tes")
    assert r_art.status_code == 200
    assert 'property="og:title"' in r_art.text
    assert "/diagrams/2025-11/page_19.jpg" in r_art.text
    assert "يَا حَافِظُ" in r_art.text

def test_herbal_article_includes_medical_disclaimer_and_canonical_redirect(client):
    r_redir = client.get("/article/nov2025_011", follow_redirects=False)
    assert r_redir.status_code in (302, 307)
    r_art = client.get(r_redir.headers["location"])
    assert "medical" in r_art.text.lower() or "physician" in r_art.text.lower()

def test_robots_health_diagrams_and_path_traversal_protection(client):
    assert "Disallow: /" in client.get("/robots.txt").text
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["issues"] >= 1 and h["articles"] >= 230
    assert client.get("/diagrams/2025-11/page_19.jpg").status_code == 200
    assert client.get("/diagrams/2025-11/..%2F..%2FREADME.md").status_code in (400, 404)

def test_404_empty_search_batch_api_and_chat_rate_limit(client_low_rate_limit):
    assert client_low_rate_limit.get("/editions/1999-01").status_code == 404
    assert client_low_rate_limit.get("/editions/2025-11/does-not-exist").status_code == 404
    assert client_low_rate_limit.get("/search").status_code == 200
    b = client_low_rate_limit.get("/api/articles/batch?ids=nov2025_011,unknown_id").json()
    assert len(b["items"]) == 1
    r1 = client_low_rate_limit.post("/api/chat", json={"question": "cold remedy"}, headers={"X-Forwarded-For": "9.9.9.9"})
    assert r1.status_code == 200 and len(r1.json()["citations"]) >= 1
    r2 = client_low_rate_limit.post("/api/chat", json={"question": "cough"}, headers={"X-Forwarded-For": "9.9.9.9"})
    assert r2.status_code == 429
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest tests/test_web.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'app.main'`).

- [ ] **Step 3: Implement `app/main.py`, editorial Jinja2 templates, `app/static/styles.css`, and `app/static/app.js`**

- **Design system (`app/static/styles.css`):** Warm parchment `#FAF7F2`, ivory cards `#FFFFFF`, emerald `#0E5A49`, antique gold `#B58A3A`, dark sanctuary `[data-theme="dark"]`, Google Fonts (`Fraunces`, `Plus Jakarta Sans`, `Amiri`, `Noto Nastaliq Urdu`), font-scale CSS variables (`--font-scale` for `A- / A / A+`), asymmetrical magazine grids, ornate typographic emerald/gold edition cover card (with optional real `cover.jpg`), RTL Arabic cards with generous `line-height: 2.25`, Naqsh image lightbox overlay, Quick-Ask slide-over drawer, and `@media print` stylesheet.
- **Templates (`app/templates/`):**
  - `base.html`: Editorial masthead, nav (`Editions`, `Search`, `Compendium`, `Saved`, `Ask AI`), `A-/A/A+` + dark-mode toggle, OpenGraph + `noindex, nofollow`, Quick-Ask floating button & drawer.
  - `home.html`: Latest Edition Cover Hero + top highlights + universal search bar + 8 "Browse by Need" cards + Curated Magazine Spread (*Haal-e-Dil* wide lead + Wazaif/Herbal/Account cards) + Editions Shelf.
  - `editions.html`: Edition Newsstand grid (ready to grow across months/years).
  - `issue.html`: Edition masthead, sticky section tabs (*Highlights*, *Editorial*, *Wazaif & Duas*, *Herbal Remedies*, *Jinn Chronicles*, *Dreams & Q&A*, *Testimonials*, *Naqsh & Diagrams*, *Margin Notes*, *Full Page Index*), magazine card grid.
  - `article.html`: Editorial reader with controls (`A-/A/A+`, Bookmark, Share WhatsApp, Copy Link, Print), summary box, verbatim Arabic cards (1-click Copy Arabic / Translit / Full), inline zoomable Naqsh scans, medical disclaimer on herbal/veterinary articles, prose translation, Key Urdu Terms table, and Prev/Next magazine page-turning.
  - `search.html`, `compendium.html`, `saved.html`, `ask.html`, `404.html`.
- **Client JS (`app/static/app.js`):** Font scale & dark theme persistence (`localStorage`), bookmark toggle + Saved count badge + `/saved` hydration via `/api/articles/batch`, 1-click Copy buttons with visual feedback, WhatsApp share link builder, Naqsh lightbox modal (Esc/backdrop close), and `/api/chat` client powering both `/ask` and the Quick-Ask drawer.

- [ ] **Step 4: Run tests to verify pass**

Run: `.venv/bin/pytest tests/test_web.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/main.py app/static/ app/templates/ tests/test_web.py
git commit -m "feat: add editorial magazine FastAPI web app, templates, and AI Q&A UI"
```

---

### Task 5: Coolify Deployment Packaging, Docs & Full Verification

**Files:**
- Create: `Dockerfile`, `.dockerignore`, `.env.example`, `tests/test_packaging.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: `app/main.py`, `kb/ubqari_kb.sqlite`, `issues/*/diagram_pages/`, `requirements.txt`.
- Produces: Coolify-ready container definition (`Dockerfile`, `.dockerignore`, `.env.example`) and updated `README.md` with local run, Coolify deploy, and monthly edition ingestion steps.

- [ ] **Step 1: Write failing tests in `tests/test_packaging.py`**

```python
def test_env_example_and_dockerfile_match_spec():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    env_text = (root / ".env.example").read_text(encoding="utf-8")
    for key in ["PORT=", "AI_PROVIDER=", "GEMINI_API_KEY=", "OPENAI_API_KEY=", "CHAT_RATE_LIMIT_PER_MIN=", "SITE_TITLE="]:
        assert key in env_text
    df_text = (root / "Dockerfile").read_text(encoding="utf-8")
    assert "python:3.12-slim" in df_text
    assert "/health" in df_text
    assert "uvicorn app.main:app" in df_text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_packaging.py -v`
Expected: FAIL (`FileNotFoundError`).

- [ ] **Step 3: Create `Dockerfile`, `.dockerignore`, `.env.example`, and update `README.md`**

- `Dockerfile`: `FROM python:3.12-slim`, `WORKDIR /app`, installs `requirements.txt`, copies `app/`, `kb/ubqari_kb.sqlite`, and `issues/` (with `.dockerignore` excluding `issues/*/extracted/`, `.venv/`, `tests/`, `raw/`, `pages/`, `kb/articles/`, `kb/viewer.html`, `kb/november_2025_kb.json`, `.git/`), `EXPOSE 8000`, `HEALTHCHECK` calling `/health` via Python `urllib.request`, `CMD` running `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`.
- `.env.example`: all env vars from Section 7 of the spec with clear comments.
- `README.md`: concise quick start (`uv` local run, Coolify deployment, adding new monthly editions under `issues/<YYYY-MM>/`).

- [ ] **Step 4: Run full verification suite**

Run: `.venv/bin/pytest -v`
Expected: All tests across `test_build_kb.py`, `test_db.py`, `test_chat.py`, `test_web.py`, and `test_packaging.py` PASS.

- [ ] **Step 5: Commit**

```bash
git add Dockerfile .dockerignore .env.example README.md tests/test_packaging.py
git commit -m "chore: add Coolify Dockerfile, env template, packaging tests, and docs"
```

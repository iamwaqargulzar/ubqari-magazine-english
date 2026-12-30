# Ubqari Magazine English — Project Handoff Guide

**Updated:** 2026-12-30  
**Repository:** `iamwaqargulzar/ubqari-magazine-english`, public, the only one, and only the `main` branch (owner's wish). The history before 2026-12-30 is in `raw/old-history.bundle` on the owner's computer: never push it, it contains bank details  
**Target Audience:** Public since 2026-12-30 (owner asked for search and AI-assistant visibility). The Python server version stays `noindex`; the public build is indexable, see README  
**Target Hosting:** Public GitHub Pages on the owner's subdomain, https://ubqari.iamwaqargulzar.com: `scripts/build_static.py` writes `_site/`, and GitHub Actions publishes it on every push to `main`, see README. Coolify still works as the alternative with Ask

## Start here (status on 2026-12-30)

| Item | State |
|---|---|
| Repository | Done. One public repository, only `main`, clean history |
| Publishing | Works. A push to `main` runs the tests, builds and deploys (`.github/workflows/publish.yml`) |
| Editions | Published: June to December 2025 and January, March, April, May 2026. December is approved by the owner; everything else waits for the owner's review |
| Still to translate | May, April, March, February, January 2025 (PDFs are in `raw/`). See which `raw/notes-<YYYY-MM>/NN.txt` files already exist: finished batches are kept there, and a month without `issues/<YYYY-MM>/issue.json` is not built. February and June to December 2026 were not found on ubqari.org |
| Web address | Done. DNS is live, GitHub has the certificate and HTTPS is enforced (2026-12-30) |
| Search visibility | On-page work is done (see section F). Search Console is not set up yet: the owner has to add and verify the site |

**Next: Google Search Console.** Help the owner add `https://ubqari.iamwaqargulzar.com/`, verify it and submit `https://ubqari.iamwaqargulzar.com/sitemap.xml`.

**Checking DNS from the owner's computer:** that network intercepts plain DNS, so `dig` gives old answers whatever server is named. Use `curl "https://8.8.8.8/resolve?name=ubqari.iamwaqargulzar.com&type=CNAME"` or `gh api repos/iamwaqargulzar/ubqari-magazine-english/pages/health` instead. To open the site while local DNS is stale: `curl --resolve ubqari.iamwaqargulzar.com:443:185.199.108.153 https://ubqari.iamwaqargulzar.com/`

**Then the next month:** the newest unfinished month of 2025, back to January. Follow `docs/monthly-workflow.md` (steps, style, QR codes, open checks). Commit a month only when all 17 batches exist and the tests pass.

**Owner's wishes:** every printed QR code becomes a working link in the text; fonts must stay easy to read.

**For the owner to decide:** whether the published back-cover scans of October and December 2025 (`diagram_pages/page_68.jpg`) should stay.

**Rules from the owner:** commit only as the owner, with no agent names or attribution lines; keep a single `main` branch; keep PDFs, bank details and the old history out of the repository. Before the first push of a new month, search its files for account and phone numbers of the magazine's agents.

---

## 1. Current State — What Is Already Built & Verified

### A. Extracted Content (November 2025 — First Edition)
- **Edition:** Monthly Ubqari Magazine — **November 2025 (`2025-11`, Issue #234, Vol. 20 No. 5)**
- **Theme:** Special Issue on Jinn (*جنات کا خاص نمبر*) · Jumada al-Awwal / Jumada al-Thani 1447 AH
- **Original Source:** https://www.ubqari.org/magazine/ubqari-magazine-november-2025 (Google Drive PDF ID: `1xBrWIr2oZQsIXfVriMiMiPo85u6CJFIM`)
- **Compiled Data:**
  - **68 / 68 PDF pages** processed and stitched into **230 articles**
  - **100 unique verbatim Arabic texts** with diacritics (*tashkeel*), English transliteration, and English meaning
  - **13 Naqsh / Taweez diagram entries** mapped to **7 verified high-res source scans** (`issues/2025-11/diagram_pages/page_{07,19,20,21,22,23,36}.jpg`)
  - **59 preserved margin notes**, **110 commercial product ads filtered out**

- **Content check (2026-12-30), against the page scans:** all Quran-verse Arabic matches the published text by letters (vowel marks not checked). Compared in detail: pages 19-23, 28 (Arabic and citations only), 29, 36, 47, 49, 52, 53, 57, 60, 63, 66. All numbered citations checked on 8, 9, 11, 12, 14, 23-38, 43-46. Other body text was not compared line by line. Fixes went into the batch JSONs: mostly Urdu digit 4 misread as 3 or 2 in citations, plus a few invented glosses. For new editions, check those two things first. Edit the batch JSONs and rebuild; never hand-edit `kb/`.
- **Misprints show both versions:** `corrections` + `correction_source` on an Arabic block (format in README). Used for the page 29 dua (three words, checked against Kitab al-Azamah) and page 31 of the PDF (one word). Vowel marks in "as printed" texts were tidied by the first extraction, so only listed words are guaranteed to match the print.
- **Known gap:** the medical note only appears on herbal and veterinary articles (`is_medical` in `app/db.py`), not on wazifa articles that claim to treat cancer, diabetes and similar.

### A2. December 2025 (`2025-12`, Issue #235) — added 2026-12-30, approved by the owner
- 68 / 68 pages translated from the page scans: **144 articles**, 77 Arabic texts, 8 page scans (`page_{27,39,43,45,50,62,64,68}.jpg`).
- Checked: all cited Quran verses against a published text by letters (not vowel marks); the page 28 (PDF 29) dua against Abi Dawud 5088 / Tirmidhi 3388. Not checked: other hadith citations against their books; body text was translated once, with only selected numbers and Arabic re-read at higher zoom.
- Articles finished on magazine page 59 are separate entries titled "Conclusion: ...". The agents' phone list, price list and bank details are left to the page scans on purpose.
- **Workflow for the next months:** render `raw/<YYYY-MM>.pdf` at 200 dpi, read each page, write plain-text notes in `raw/notes-<YYYY-MM>/NN.txt` (format described in `scripts/pages_to_batch.py`), convert with `.venv/bin/python scripts/pages_to_batch.py NOTES BATCH`, then build. Correct a month by editing its notes and converting again.

### A3. October 2025 (`2025-10`, Issue #233) — added 2026-12-30, waiting for the user's review
- 68 / 68 pages translated from the page scans: **151 articles**, 77 Arabic texts, 7 page scans (`page_{27,39,44,50,62,64,68}.jpg`). Notes are in `raw/notes-2025-10/`, same workflow as December. PDF page = magazine page + 1.
- Checked: all 32 Quran entries against a published text by letters (not vowel marks); Arabic wazaif and recipe amounts re-read at higher zoom. Not checked: hadith citations against their books (except the two used for corrections); body text was translated once and not proofread line by line.
- Misprints shown in both versions: PDF 39 (two duas, four words). Kept as printed and marked: PDF 65 "eighteen (19) years".
- Articles finished on magazine page 59 are "Conclusion: ..." entries; phone lists, prices and bank details are left to the page scans.

### B. Multi-Edition Pipeline & SQLite FTS5 (`scripts/build_kb.py`, `app/text_norm.py`)
- Migrated source batches and diagram scans into edition-wise folders under `issues/<YYYY-MM>/` (`issue.json`, `extracted/batch_*.json`, `diagram_pages/page_XX.jpg`, optional `cover.jpg`).
- Removed all hardcoded `/home/antigravity/ubqari-kb` paths; everything resolves relative to repo root.
- Multi-edition SQLite schema (`kb/ubqari_kb.sqlite`) with `issues`, `articles`, `arabic_blocks`, `key_terms`, `margin_notes`, and `kb_fts` (`UNIQUE(issue_id, slug)`).
- **Diacritic-insensitive Arabic search:** Verified that SQLite `unicode61 remove_diacritics 2` does not strip Arabic *tashkeel*, so `app/text_norm.py` normalizes Arabic/Urdu into a dedicated auxiliary FTS column (`normalized_ar`). Unvoweled queries like `يا قهار` match `يَا قَهَّارُ`, while `arabic_blocks` and snippets keep 100% verbatim diacritized Arabic.

### C. Web App & Two-Page Magazine Reader (`app/`)
- **Design direction (important!):** The user dislikes generic SaaS/AI looks (bubbly cards, pill badges, stat chips, fake emerald/gold boxes, floating chat buttons), and asked for a site that really stands out. The earlier cream-paper/thin-serif/clay version was replaced on 2026-12-30. The look now comes from the magazine's own cover and inside pages: teal field, navy pennant, vermilion, eight-point star lattice, arched white list, boxed "strip" running heads. Fonts: Source Serif 4 bold (headlines), Source Sans 3 (text, transliteration, interface), Gulzar (Urdu), Amiri (Arabic). The owner found Rakkas and Alegreya hard to read; transliteration must be upright, in the full ink colour, never pale italic. Avoid letterspaced uppercase labels, numbered sections, arrows in button text and stat chips.
- **Motion:** star lattice on the home cover (canvas, `initLattice`) and the reader's 3D page turn (`turnLeaf`). Both respect `prefers-reduced-motion`.
- **Shared template partials:** `_head`, `_cover` (3D closed book), `_rows`, `_arabic`, `_lightbox`.
- **Flagship Two-Page Spread Magazine Reader (`/editions/{issue_id}/read`):**
  - Open-book two-page spread across all 68 physical pages (`GET /api/editions/{issue_id}/pages.json`), realistic central spine binding crease, running page headers and serif folios, keyboard `←`/`→` arrows, bottom hairline page scrubber, slide-over Contents drawer, Single Page / Two-Page Spread toggle (automatic Single Page + touch swipe on mobile), Fullscreen mode, inline verbatim Arabic plates with Copy buttons, zoomable original Naqsh plates, continuation callouts on multi-page articles, and real page marginalia at the foot of each page.
- **Full Site Routes:**
  - `GET /` — Editorial Frontpage (Current Edition cover plate + highlights, universal archive search line, 8-item ruled *Index by Need* directory, selected reading spread, Editions shelf)
  - `GET /editions` — Editions Newsstand
  - `GET /editions/{issue_id}` — Edition Table of Contents & Section Index (with direct launch into the Magazine Reader)
  - `GET /editions/{issue_id}/read?p=N` — Two-Page Spread / Page-by-Page Magazine Reader
  - `GET /editions/{issue_id}/{slug}` (+ `/article/{article_id}` canonical redirect) — Focused Article Reading Room (`A−/A/A+`, Paper/Dark mode, on-device Save, WhatsApp Share with OpenGraph preview cards, Copy Link, Print, verbatim Arabic plates, inline zoomable Naqsh scans, medical disclaimer on herbal/veterinary articles, glossary, Prev/Next article)
  - `GET /search` — Cross-edition FTS5 search with Edition, Category, and Family Need filters
  - `GET /compendium` — Searchable cross-edition Arabic Compendium with 1-click Copy & citations
  - `GET /saved` — Private on-device bookmarks (`localStorage` + `/api/articles/batch`)
  - `GET /ask` — Grounded AI Q&A Desk
  - `GET /diagrams/{issue_id}/{filename}` & `GET /issues-media/{issue_id}/{filename}` — Image-allowlisted, path-traversal-protected static serving
  - `GET /topics/{key}` — Topic pages, one for each entry in `NEED_PRESETS` (`app/db.py`)
  - `GET /about` — About page and common questions (`FAQ` in `app/main.py`)
  - `GET /robots.txt` (`Disallow: /` on the Python server only) & `GET /health` (live SQLite stats + AI provider status)

### D. Grounded AI Q&A (`app/chat.py`, `POST /api/chat`)
- Bilingual query expansion (strips English/Roman-Urdu stopwords, maps domain synonyms like `sugar`↔`diabetes`, `khansi`↔`cough`, `jadu`↔`magic/sihr`, `rizq`↔`sustenance`, `shadi`↔`marriage`, `aulad`↔`infertility`) with per-concept interleaved retrieval so generic words like `totka` don't drown out specific symptoms.
- Supports **Gemini** (`GEMINI_API_KEY`, default `gemini-2.5-flash`) or **OpenAI-compatible** (`OPENAI_API_KEY`, optional `OPENAI_BASE_URL`, default `gpt-4o-mini`) via `httpx`.
- **Strict Arabic Guardrail:** System prompt forbids the LLM from re-typing Arabic; backend attaches verbatim `arabic_blocks` directly from SQLite for cited `[article_id]` references only (zero unrelated cards when LLM says no match found).
- **Graceful Degradation & Protection:** Without an API key (or on upstream errors, logged safely without exposing API keys), degrades cleanly to ranked FTS5 matches + verified Arabic cards. Sliding-window per-IP rate limiter (`CHAT_RATE_LIMIT_PER_MIN=15`) using `X-Real-IP` / rightmost `X-Forwarded-For` IP (Coolify/Traefik spoof-safe).

### E. Coolify Packaging & Tests
- `Dockerfile` (`python:3.12-slim`, `uvicorn app.main:app`, built-in `/health` `HEALTHCHECK`), `.dockerignore`, `.env.example`, `requirements.txt`, `requirements-dev.txt`.
- **32 / 32 pytest tests passing** (`.venv/bin/pytest -v`), including regression tests from a full whole-branch code review.

### F. Public site and search visibility
- `scripts/build_static.py` crawls the app and writes `_site/`: all pages, `sitemap.xml` (all pages), `robots.txt`, `llms.txt`, `search-index.json` and `404.html`. `app/static/static-site.js` runs Search and the Arabic filters in the browser.
- `app/templates/_seo.html` holds canonical links, share previews and structured data. Article pages show their Roman Urdu title, for searches such as "khansi ka totka".
- The README is written for visitors first. Add each new month to its table. The GitHub description, website link and 20 topics are set.
- Known difference: browser search matches all words, not the exact phrase, so a few searches return more results than the Python server.
- No permission from Idara Ubqari is on record. The site and README say it is unofficial and that the rights belong to them.

---

## 2. Repository Structure

```text
ubqari-magazine-english/
├── HANDOFF.md                          # This handoff guide
├── README.md                           # Quick start, Coolify deploy & monthly ingestion
├── Dockerfile / .dockerignore          # Single-container Coolify build
├── .env.example                        # Environment variables template
├── requirements.txt / requirements-dev.txt
├── docs/superpowers/
│   ├── specs/2026-12-29-ubqari-magazine-kb-design.md
│   └── plans/2026-12-29-ubqari-magazine-kb.md
├── raw/                                # Monthly PDFs (git-ignored) and page notes
├── issues/
│   ├── 2025-12/, 2025-10/              # Same layout, 17 batches each
│   └── 2025-11/
│       ├── issue.json                  # Edition metadata (add issues/<YYYY-MM>/ for new months)
│       ├── cover.jpg                   # Real cover, page 1 of the PDF
│       ├── extracted/batch_01..09.json # Raw per-page structured extractions (68 pages)
│       └── diagram_pages/page_*.jpg    # 7 high-res Naqsh/diagram scan pages
├── kb/
│   ├── ubqari_kb.sqlite                # Multi-edition SQLite + FTS5 database (compiled)
│   ├── articles/<YYYY-MM>/             # Obsidian/Notion-ready Markdown files
│   ├── INDEX.md / arabic_compendium.md / margin_notes.md
│   └── november_2025_kb.json / viewer.html (legacy, local only: they contain bank details, so git ignores them)
├── .github/workflows/publish.yml       # Test, build and publish on every push to main
├── scripts/
│   ├── build_static.py                 # Public site -> _site/ (git-ignored)
│   ├── pages_to_batch.py               # Page notes -> batch JSON
│   ├── build_kb.py                     # Multi-edition compiler (issues/* -> kb/ubqari_kb.sqlite + MD)
│   └── search_kb.py                    # CLI FTS5 search (--issue, --category, Arabic-normalized)
├── app/
│   ├── main.py                         # FastAPI app, HTML routes, JSON APIs, /health, /robots.txt
│   ├── db.py                           # Read-only KBStore, FTS5 search, Browse-by-Need, get_issue_pages
│   ├── chat.py                         # Grounded RAG Q&A, bilingual expansion, Gemini/OpenAI, RateLimiter
│   ├── config.py                       # Env-based Settings
│   ├── formatting.py                   # XSS-safe prose/snippet/citation Markdown renderers
│   ├── text_norm.py                    # Arabic/Urdu diacritic & letter-variant normalization
│   ├── templates/                      # Jinja2 templates (base, home, editions, issue, reader, article, search, compendium, ask, saved, about, topic, _seo, 404)
│   └── static/                         # styles.css (magazine print look + spread reader) app.js & static-site.js (public build only)
└── tests/                              # 32 pytest tests (build, db, chat, web, packaging)
```

---

## 3. Running & Verifying Locally

```bash
# 1. Environment (already installed in .venv via uv; recreate if needed)
uv venv --python 3.12 && uv pip install -r requirements-dev.txt

# 2. Run full test suite (32 tests)
.venv/bin/pytest -v

# 3. Run local web server
.venv/bin/uvicorn app.main:app --reload --port 8000
# Open http://localhost:8000 and http://localhost:8000/editions/2025-11/read

# 4. Rebuild SQLite + Markdown after adding/editing any edition in issues/<YYYY-MM>/
.venv/bin/python scripts/build_kb.py

# 5. CLI search
.venv/bin/python scripts/search_kb.py "يا قهار"
```

---

## 4. Open Next Steps for the Next Agent

1. **Search Console:** see "Start here" at the top.
2. **Coolify** is optional and only needed for Ask.
3. **Adding future monthly Ubqari editions:**
   - The user wants all of 2025 added. PDFs come from the publisher's own pages (`https://www.ubqari.org/magazine/ubqari-magazine-<month>-2025`), about 366 MB together. **All downloaded to `raw/<YYYY-MM>.pdf`** (git-ignored). Google Drive file IDs:
     - 2025-01: `1vOgrq7D1RvPEWsTc8B4U0krxhF74M1QZ`
     - 2025-02: `1ytg-kQaKUOPm1usM-qhK-Fmm15GX5Pwd`
     - 2025-03: `1YNvnWkLl6rW6Ahg6rf40Isw--NyOu7U0`
     - 2025-04: `1UhY_g6tyWUGbFg-0KM9oIir3QtLpeOmU`
     - 2025-05: `1Svm4MHWlcVkxCBzYIGq_LHTk414-Ysb-`
     - 2025-06: `1nHkanTjkam8SCfwmSaER9rtzp0-SYm6l`
     - 2025-07: `1swLhmafZLuZvyPwt9lY0H-lUJ3-ZWll1`
     - 2025-08: `1c-LKPenTZtwyhMMAarRaYNzrHmZHDVbg`
     - 2025-09: `1tp9mZHEdXsqggQ-gJKfvdnuhszQnzsbV`
     - 2025-10: `1srHSHXKYIh5HiBlDlxmKTM7kgEH433CN`
     - 2025-12: `1UFQPPwk0HUwD9jQP_TeTbcwFLo9-Hiwp`
   - **2026:** January, March, April and May are also downloaded to `raw/<YYYY-MM>.pdf` (68 pages each) and translated. February and June to December 2026 were not found on ubqari.org. Google Drive file IDs:
     - 2026-01: `1SxuQfQBd1Q2B1-SvGZLik8uvRta-V2Mv`
     - 2026-03: `1r8XeEBR2D5QhTdkyEPGnEALYaThS6mZV`
     - 2026-04: `1cuL9phZdgbmXYpXjFWgcoEM0SBWJUyhZ`
     - 2026-05: `1b75cP6Xa_jhPby51ZsmUDrdbwG0-9SdA`
   - Download the monthly PDF from `https://www.ubqari.org/magazine/<slug>`, render to 200 DPI JPGs, extract into `issues/<YYYY-MM>/extracted/batch_*.json` using the same schema as `issues/2025-11/extracted/`, copy diagram scan pages into `issues/<YYYY-MM>/diagram_pages/`, create `issues/<YYYY-MM>/issue.json` (plus optional `cover.jpg`), run `.venv/bin/python scripts/build_kb.py`, and run `.venv/bin/pytest -v`.
4. **Optional Deferred Minors (from whole-branch code review — polish only, not blockers):**
   - `scripts/search_kb.py` throws FTS5 syntax error on whitespace-only CLI queries (reuse `sanitize_fts_tokens`).
   - `app/formatting.py`: support `* ` bullets and multi-line `## ` headings from LLMs; use control-char snippet markers instead of `[[`/`]]`.
   - `app/main.py`: add custom HTML `404.html` handler for unmatched non-`/api/` paths and unknown `/article/{id}`; avoid duplicate `list_issues()` calls on `/` and `/editions`.
   - `app/chat.py`: evict empty expired IP buckets in `RateLimiter._hits`.
   - `tests/test_build_kb.py`: avoid mutating live repo `kb/ubqari_kb.sqlite` inside `test_build_all_on_real_repo_compiles_november_2025` (copy or build into `tmp_path`).

---

## 5. Copy-Paste Prompt for the Incoming Agent

> Read `HANDOFF.md`, `docs/monthly-workflow.md` and `README.md` fully first. Then continue with the newest unfinished month of 2025, and publish each month when it is complete. Help me finish Google Search Console if it is not set up yet.

# Ubqari Magazine Knowledge Base — Editorial Web App & AI Q&A Design

**Date:** 2026-12-29  
**Status:** Draft (Pending Approval)  
**Target Deployment:** Coolify (Single Docker Container)

---

## 1. Intent & Why

The current offline viewer (`kb/viewer.html`) proves the November 2025 issue extraction works, but feels like a flat developer utility rather than something inviting to browse or share. This project revamps the Knowledge Base into a **warm, edition-wise digital magazine and remedy/wazifa research hub** built to be shared freely with **family and friends in need**.

People opening a link from WhatsApp on their phone—whether an elder looking for a morning wazifa, someone seeking an herbal remedy for chronic cough or diabetes, or a reader browsing the latest Special Issue on Jinn—should immediately feel welcomed by calm, legible editorial typography, crystal-clear verbatim Arabic with diacritics, and effortless ways to browse, search, ask questions, and share remedies.

At the same time, the underlying data pipeline and database must be **edition-wise from day one**, so adding December 2025, January 2026, or older back issues later requires zero UI rework.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
1. **Blended Magazine + Research Experience:**
   - **Magazine Mode:** An **Editions Newsstand** where each monthly issue opens into an editorial cover hero, Table of Contents, curated magazine sections (*Haal-e-Dil*, *Wazaif & Duas*, *Herbal Remedies*, *Jinn Chronicles*, *Dreams & Q&A*, *Testimonials*, *Margin Notes*), inline Naqsh/diagram scan viewer with zoom, and Prev/Next article page-turning.
   - **Research & Relief Mode:** Cross-edition **"Browse by Need"** directory (Protection & Magic, Healing & Illness, Diabetes, Infertility, Rizq & Sustenance, Marriage & Family, Peace & Durood), instant multi-script full-text search (English, Arabic, transliteration, Roman Urdu), and a cross-edition searchable **Arabic Compendium**.
2. **Grounded AI Q&A Assistant ("Ask Ubqari") in v1:**
   - Family members can ask questions in plain English, Roman Urdu, or Arabic (e.g., *"What wazifa helps with fear at night?"* or *"Any totka for persistent winter cold?"*).
   - Uses SQLite FTS5 retrieval to ground answers strictly in the Knowledge Base, displays clickable `Issue • Mag p. X` citations, and **renders verbatim Arabic & transliteration cards directly from SQLite**—never letting the LLM regenerate Arabic from memory.
3. **Family-First Accessibility & Sharing:**
   - **Open private link** (anyone with the link can read; no login wall), with `robots.txt` (`Disallow: /`) and `<meta name="robots" content="noindex, nofollow">` so search engines do not index it publicly.
   - Server-rendered article pages with rich OpenGraph (`og:title`, `og:description`) metadata so links shared in WhatsApp display clean preview cards.
   - 1-tap **Copy Arabic**, **Copy Transliteration**, **Share to WhatsApp**, **Print**, adjustable text size (`A- / A / A+`), light/dark sanctuary themes, and browser-local **Saved Library** (`localStorage`) for bookmarking daily wazaif/remedies without accounts.
4. **Multi-Edition Data Pipeline:**
   - Clean `issues/<YYYY-MM>/` directory layout so every monthly issue is self-contained (`issue.json`, `extracted/batch_*.json`, `diagram_pages/page_*.jpg`, optional `cover.jpg`).
   - Refactor `scripts/build_kb.py` and `scripts/search_kb.py` to remove hardcoded `/home/antigravity/ubqari-kb` paths and build a unified multi-edition `kb/ubqari_kb.sqlite`.
5. **One-Click Coolify Deployment:**
   - Single lightweight `Dockerfile` (Python 3.12 + FastAPI + SQLite), `.dockerignore`, `.env.example`, and `/health` endpoint—no external database container needed.

### Non-Goals (v1)
- User accounts, authentication, or cross-device cloud-synced bookmarks.
- Browser-based PDF upload/extraction admin UI (new monthly issues continue to be ingested into `issues/<YYYY-MM>/`, compiled with `scripts/build_kb.py`, and deployed via Git push to Coolify).
- Vector embeddings / external Postgres (`pgvector`) — SQLite FTS5 BM25 + bilingual synonym expansion is fast, free, and single-file; semantic embeddings remain a Phase 2 upgrade.
- Re-introducing filtered commercial Ubqari product advertisements.

### Anti-Goals (Failure Modes to Avoid)
- Looking like a cold SaaS admin panel or bare documentation list instead of a serene, dignified editorial magazine.
- Hallucinated, truncated, un-diacritized, or cramped Arabic script.
- Cluttered or awkward mobile UX (most family readers will arrive via mobile WhatsApp links).
- Breaking core browsing/search when no LLM API key is configured (AI Q&A must degrade gracefully to ranked FTS5 search results if no key is present).

---

## 3. Approaches Considered

| Approach | Description | Trade-Offs |
|---|---|---|
| **1. Single-Container FastAPI + SQLite FTS5 Web App** *(Selected)* | Server-rendered Jinja2/HTML/CSS/vanilla JS magazine UI + JSON APIs + grounded `/api/chat` RAG endpoint backed directly by `kb/ubqari_kb.sqlite`. | Matches existing Python repo stack; zero Node build step; automatic WhatsApp OpenGraph previews; scales smoothly to dozens of editions; supports AI Q&A and rate limiting; runs in one tiny Docker container on Coolify. |
| **2. Static Multi-Edition Magazine Site** | Pre-rendered static HTML/CSS/JS + client-side search chunks (e.g., Pagefind). | Ultra-simple static hosting, **but** cannot host a secure server-side AI Q&A endpoint (`/api/chat`) without a separate backend, and client-side search scales poorly across many editions. |
| **3. Full Community Portal** | Approach 1 + user logins, cloud bookmark sync, vector DB, and browser PDF uploader. | Heavy upfront complexity (auth, migrations, background vision jobs) before family readers have validated the v1 reading experience. |

**Decision:** **Approach 1**, with **open link access** (anyone with the link can read, `noindex` for privacy) and the **AI Q&A assistant included in v1**.

---

## 4. Multi-Edition Data Layout & SQLite Schema

### Repository Structure
To support multiple monthly editions cleanly without breaking existing files, source issue data moves under `issues/<issue_id>/` while compiled outputs stay in `kb/`:

```text
ubqari-knowledge-base/
├── issues/
│   └── 2025-11/
│       ├── issue.json                  # Edition metadata (issue_id, issue_number, volume, month, hijri, theme_en, theme_ur, source_url, pdf_pages, cover_image)
│       ├── extracted/
│       │   └── batch_01.json .. batch_09.json
│       └── diagram_pages/
│           └── page_07.jpg .. page_36.jpg
├── kb/                                 # Generated artifacts (output of scripts/build_kb.py)
│   ├── ubqari_kb.sqlite                # Multi-edition SQLite + FTS5 database
│   ├── articles/                       # Backwards-compatible Markdown vault (<issue_id>/<slug>.md or flat for single issue)
│   ├── INDEX.md
│   ├── arabic_compendium.md
│   └── margin_notes.md
├── scripts/
│   ├── build_kb.py                     # Multi-edition compiler using repo-relative paths
│   └── search_kb.py                    # CLI FTS5 search using repo-relative paths
├── app/
│   ├── main.py                         # FastAPI entrypoint, HTML routes, static mounts, /health, /robots.txt
│   ├── db.py                           # Read-only SQLite query helpers, FTS5 search, Browse-by-Need queries
│   ├── chat.py                         # Grounded RAG retrieval, synonym expansion, Gemini/OpenAI HTTP client, rate limiter
│   ├── config.py                       # Environment configuration
│   ├── templates/                      # Jinja2 editorial templates (base, home, editions, issue, article, search, compendium, ask, saved)
│   └── static/                         # Editorial CSS (tokens, typography, magazine grid, print styles) + lightweight vanilla JS
├── Dockerfile
├── .dockerignore
├── .env.example
└── requirements.txt
```

*Note on existing files:* Existing `extracted/` and `kb/diagram_pages/` will be migrated into `issues/2025-11/` during implementation so November 2025 follows the exact multi-edition convention. `kb/november_2025_kb.json` and `kb/viewer.html` may be kept or regenerated as legacy offline exports (builder's call, kept out of the Docker image via `.dockerignore` to keep the container lean).

### SQLite Schema (`kb/ubqari_kb.sqlite`)
All tables are keyed by `issue_id` (e.g., `"2025-11"`):

- **`issues`**:
  - `issue_id TEXT PRIMARY KEY` (e.g., `"2025-11"`)
  - `issue_number INTEGER` (`234`), `volume INTEGER` (`20`), `number INTEGER` (`5`)
  - `month_label TEXT` (`"November 2025"`), `sort_date TEXT` (`"2025-11-01"`)
  - `hijri TEXT`, `theme_en TEXT`, `theme_ur TEXT`, `source_url TEXT`
  - `pdf_pages INTEGER`, `article_count INTEGER`, `arabic_count INTEGER`, `diagram_count INTEGER`, `margin_note_count INTEGER`
  - `cover_image TEXT` (nullable relative path under `issues/<issue_id>/`, e.g. `"cover.jpg"`; UI falls back to a typographic editorial cover when null)
- **`articles`**:
  - `id TEXT PRIMARY KEY` (e.g., `"2025-11_051"` or `"nov2025_051"` — preserve `"nov2025_NNN"` for `2025-11` for backwards compatibility, or use `<issue_id>_<NNN>` consistently; let's preserve `nov2025_NNN` for existing IDs or use `issue_id` + `slug` in URLs so slugs stay readable)
  - `issue_id TEXT NOT NULL REFERENCES issues(issue_id)`
  - `article_num INTEGER NOT NULL` (magazine reading order within issue)
  - `slug TEXT NOT NULL` (unique within `issue_id`)
  - `mag_pages TEXT`, `pdf_pages TEXT`, `pdf_pages_json TEXT` (JSON array of ints, e.g. `[19]`, used to resolve exact diagram image paths `/diagrams/<issue_id>/page_19.jpg`)
  - `category TEXT NOT NULL`, `author TEXT`
  - `title_en TEXT NOT NULL`, `title_ur TEXT`, `title_roman_ur TEXT`
  - `summary_en TEXT`, `body_en TEXT NOT NULL`
  - `tags TEXT` (comma-separated lowercase tags), `tags_json TEXT` (JSON array)
  - `has_visual_diagram INTEGER DEFAULT 0`, `visual_diagram_notes_json TEXT` (JSON array of notes)
  - `diagram_images_json TEXT` (JSON array of verified existing filenames in `issues/<issue_id>/diagram_pages/`, e.g. `["page_19.jpg"]`, resolved at build time so the web app never renders broken `<img>` tags)
- **`arabic_blocks`**:
  - `id INTEGER PRIMARY KEY AUTOINCREMENT`
  - `article_id TEXT NOT NULL REFERENCES articles(id)`
  - `issue_id TEXT NOT NULL REFERENCES issues(issue_id)`
  - `type TEXT`, `reference TEXT`, `arabic TEXT NOT NULL`, `transliteration TEXT`, `translation_en TEXT`
- **`key_terms`**:
  - `id INTEGER PRIMARY KEY AUTOINCREMENT`
  - `article_id TEXT NOT NULL REFERENCES articles(id)`
  - `term_en TEXT`, `roman_ur TEXT`, `urdu TEXT`
- **`margin_notes`**:
  - `id INTEGER PRIMARY KEY AUTOINCREMENT`
  - `issue_id TEXT NOT NULL REFERENCES issues(issue_id)`
  - `mag_page INTEGER`, `pdf_page INTEGER`, `note TEXT NOT NULL`
- **`kb_fts` (FTS5 virtual table)**:
  - Columns: `article_id UNINDEXED`, `issue_id UNINDEXED`, `category`, `title_en`, `title_roman_ur`, `title_ur`, `summary_en`, `body_en`, `arabic_text`, `transliterations`, `tags`, `terms`
  - **Arabic diacritic-insensitive indexing (verified against SQLite 3.55):** SQLite's `unicode61 remove_diacritics 2` does *not* strip Arabic *tashkeel/harakat* (so unvoweled `يا قهار` misses `يَا قَهَّارُ`). Therefore `scripts/build_kb.py` indexes both original and Python-normalized (tashkeel-stripped + alef/alef-maksura normalized) Arabic/Urdu text inside `kb_fts`, and the search layer applies the same normalization to incoming queries—while `arabic_blocks` and `articles` always store and display the **100% verbatim diacritized Arabic**.

---

## 5. Visual Design & User Experience

### Aesthetic Direction: "Warm Editorial Islamic Magazine"
- **Palette (Light / Paper Mode — Default):**
  - Page Canvas: Warm parchment `#FAF7F2`
  - Cards & Reading Sheet: Pure soft ivory `#FFFFFF` with `#E8E1D5` hairline borders
  - Primary Accent: Deep Masjid Emerald `#0E5A49`
  - Editorial Highlight: Antique Gold `#B58A3A` (issue badges, section rules, drop-caps, decorative frames)
  - Text: Charcoal Ink `#1C1B18` (primary), Warm Slate `#5E584F` (metadata/secondary)
  - Arabic Callout Card: Soft Sage Parchment `#F2F7F5` with an emerald/gold right border
- **Palette (Dark Sanctuary Mode — Toggleable, saved in `localStorage`):**
  - Canvas `#111513`, Cards `#19201D`, Borders `#2B3631`, Ink `#F2EFE9`, Emerald `#34D399`, Gold `#D8B36A`.
- **Typography (Google Fonts with clean system fallbacks):**
  - English Magazine Headlines & Editorial Titles: `Fraunces` (or `Cormorant Garamond`)
  - English Body & UI: `Plus Jakarta Sans` (`16px` base, comfortable `66ch` reading measure, adjustable via `A- / A / A+` controls)
  - Arabic Script (Verbatim): `Amiri` (`1.5rem–1.75rem`, `line-height: 2.25`, `direction: rtl`, crisp tashkeel rendering)
  - Urdu Titles & Masthead Accents: `Noto Nastaliq Urdu` (`line-height: 2.4`, used intentionally for issue mastheads and Urdu article subtitles)

### Screen Layouts

#### A. Home (`/`) — Blend of Latest Magazine + Research & Needs Hub
```text
+-------------------------------------------------------------------+
|  [Masthead] UBQARI KNOWLEDGE BASE   Editions | Compendium | Ask AI |
|             ماہنامہ عبقری            [Saved (0)] [A+/A-] [Dark]     |
+-------------------------------------------------------------------+
|  [ Search remedies, wazaif, Arabic, Roman Urdu... ] [Search] [Ask]|
+-------------------------------------------------------------------+
|  FEATURED EDITION (Editorial Spread)                              |
|  +-----------------+   NOVEMBER 2025 • ISSUE #234 • 1447 AH       |
|  |  [Typographic   |   Special Issue on Jinn  (جنات کا خاص نمبر)  |
|  |   Emerald/Gold  |   68 pages • 230 entries • 100 Arabic texts  |
|  |   Magazine      |   • Highlight 1  • Highlight 2               |
|  |   Cover Card]   |   [ Open Magazine Issue -> ] [ Editorial ]   |
|  +-----------------+                                              |
+-------------------------------------------------------------------+
|  BROWSE BY NEED (Cross-Edition Quick Relief for Family)           |
|  [Protection & Jinn] [Healing & Illness] [Diabetes] [Rizq & Home] |
|  [Marriage & Family] [Durood & Peace] [Naqsh Scans] [Dreams Q&A]  |
+-------------------------------------------------------------------+
|  CURATED FROM THIS EDITION (Asymmetrical Magazine Grid)           |
|  [Haal-e-Dil Feature Card (wide)] | [Featured Wazifa + Arabic]    |
|  [Herbal Totka Card]              | [Jinn Chronicle Card]         |
+-------------------------------------------------------------------+
|  EDITIONS SHELF (Grows as monthly issues are added)               |
|  [ Nov 2025 (#234) ]   [ + More Monthly Editions Coming Soon ]    |
+-------------------------------------------------------------------+
```

#### B. Magazine Issue View (`/editions/2025-11`)
- Full editorial masthead banner for the selected edition (cover card, Hijri & Gregorian date, theme, stats).
- Sticky **Section Strip** matching how a reader flips through Ubqari: *Highlights*, *Editorial (Haal-e-Dil)*, *Wazaif & Duas*, *Herbal Remedies*, *Jinn & Spiritual Accounts*, *Dreams & Q&A*, *Testimonials*, *Naqsh & Diagrams (13)*, *Margin Notes (59)*, and *Full Issue Index (by Page Order)*.
- Magazine-style card layout (lead story + 2–3 column responsive editorial grid) showing magazine page badges, Arabic snippet preview indicator, and Naqsh thumbnail indicator.

#### C. Magazine Article Reading View (`/editions/2025-11/<slug>`)
```text
+-------------------------------------------------------------------+
|  Editions / Nov 2025 (#234) / Wazaif & Duas • Mag p. 18           |
|  [A- A A+]  [Bookmark]  [Share WhatsApp]  [Copy Link]  [Print]    |
+-------------------------------------------------------------------+
|  Wazaif, Duas & Spiritual Practices                               |
|  A Gift from the Jinn for Difficulties and Problems               |
|  مشکلات مصائب اور مسائل کیلئے جنات کا تحفہ!   (Noto Nastaliq)      |
|  Mushkilat Masaib Aur Masail Ke Liye Jinnat Ka Tohfa!             |
+-------------------------------------------------------------------+
|  > Summary callout box (gold accent border)                       |
+-------------------------------------------------------------------+
|  +-------------------------------------------------------------+  |
|  | VERBATIM ARABIC • ASMA UL HUSNA      [Copy Arabic][Translit]|  |
|  |             يَا حَافِظُ | يَا كَرِيمُ | يَا حَيُّ ... (RTL)  |  |
|  | Ya Hafizu | Ya Kareemu | Ya Hayyu ...                       |  |
|  | O Preserver | O Generous | O Ever-Living ...                |  |
|  +-------------------------------------------------------------+  |
|  [Full English Translation — clean editorial prose, drop-cap on   |
|   editorial features, gentle medical disclaimer on herbal pieces] |
|  [Inline Naqsh / Diagram Scan Card — click image for zoom modal]  |
|  [Key Urdu & Spiritual Terms Glossary Table]                      |
+-------------------------------------------------------------------+
|  <- Previous (Mag p. 17)         [Back to Nov 2025]   Next (p.18)->|
+-------------------------------------------------------------------+
```

#### D. Search & Research Hub (`/search`), Arabic Compendium (`/compendium`), Saved Library (`/saved`)
- **`/search`**: Multi-script FTS5 search with Edition dropdown (`All Editions` / specific edition), Category pills, Need filter, highlighted match snippets, and clear empty-state suggestions.
- **`/compendium`**: All unique verbatim Arabic texts across editions grouped/filterable by type (`Quran Verse`, `Dua`, `Wazifa`, `Asma-ul-Husna`, `Durood`, `Hadith`, `Phrase`) and edition, with instant search, 1-click Copy, and clickable article citations.
- **`/saved`**: Reads bookmarked article IDs from `localStorage` and fetches their details via `/api/articles/batch` (or lightweight lookup), giving family members a personal "My Wazaif & Remedies" list without needing accounts.

#### E. Ask Ubqari — Grounded AI Q&A (`/ask` + Quick-Ask Drawer)
- Accessible from the top nav (`/ask`) and via a clean floating button / search bar shortcut.
- Includes 4–6 thoughtful starter prompts for family members (e.g., *"What remedies are in the magazine for chronic cough or asthma?"*, *"Share a verified wazifa for protection of the home"*, *"What does this issue say about diabetes remedies?"*).
- Optional **Edition Scope** selector (`All Editions` default, or restrict to a specific issue).
- Response layout:
  1. Clear, compassionate English answer with clickable inline citations (`[Nov 2025 • Mag p. 18]`).
  2. **Verbatim Arabic & Transliteration Cards** rendered directly from SQLite for every cited article that contains Arabic blocks (each with 1-click Copy Arabic / Copy Transliteration / Open Full Article).
  3. **Referenced Articles** compact card strip (including Naqsh indicator if the source has a diagram scan).
  4. Automatic gentle **Medical Note** banner whenever any cited article has category `herbal_remedy` or `veterinary_remedy`.

---

## 6. AI Q&A Grounding, Retrieval & Safety Design

### Retrieval Pipeline (`app/chat.py`)
1. **Query Normalization & Bilingual Expansion:**
   - Clean punctuation, strip common English/Roman-Urdu filler words (*what, is, the, for, any, please, bataein, ka, ke, liye*), and apply a small domain synonym map (`sugar`↔`diabetes`, `jadu`↔`magic sorcery sihr`, `rizq`↔`sustenance wealth livelihood`, `shadi`↔`marriage`, `aulad`↔`infertility childless`, `khansi`↔`cough`, `dama`↔`asthma`, `nazar`↔`evil eye`, `kharish`↔`itching`).
   - Run an FTS5 `kb_fts` query combining phrase/AND match (high weight) with OR token match (fallback recall), optionally filtered by `issue_id`, returning top **6 articles** + their associated `arabic_blocks` and `key_terms`.
2. **Strict Grounding & Verbatim Arabic Guardrail:**
   - Pass each retrieved article's `id`, `issue_month`, `mag_pages`, `category`, `title_en`, `summary_en`, truncated `body_en`, and numbered list of Arabic block titles/references (with their transliteration/meaning for context) to the LLM.
   - System prompt enforces:
     - Answer strictly from the provided Ubqari excerpts; if the excerpts don't cover the question, state clearly that no matching entry was found in the loaded editions.
     - Cite sources using exact `[article_id]` markers (e.g., `[nov2025_055]`).
     - **Do not write or re-type Arabic script in your reply**; instead refer readers to the verified Arabic cards shown below.
   - The backend parses cited `[article_id]` markers (falling back to top retrieved articles if the model mentions them without brackets), attaches the **verbatim `arabic_blocks`** directly from SQLite, and returns structured JSON so the frontend renders guaranteed-exact Arabic with diacritics.
3. **LLM Provider Configuration & Guardrails:**
   - Uses `httpx` directly against REST APIs (no heavy SDK bloat):
     - **Gemini** (`GEMINI_API_KEY`, default `gemini-2.5-flash`)
     - **OpenAI-compatible** (`OPENAI_API_KEY`, optional `OPENAI_BASE_URL`, default `gpt-4o-mini`)
     - `AI_PROVIDER=auto|gemini|openai` (defaults to `auto`: uses Gemini if `GEMINI_API_KEY` is set, else OpenAI if `OPENAI_API_KEY` is set, else disables LLM generation cleanly).
   - **Graceful Degradation:** When no API key is configured, `/api/chat` returns `ai_enabled: false` plus the top matching FTS5 articles and their verbatim Arabic blocks so family members still get useful results immediately.
   - **Abuse Protection for Open Link:** In-memory sliding-window rate limit per client IP (default `CHAT_RATE_LIMIT_PER_MIN=15`, respecting `X-Forwarded-For` from Coolify/Traefik) plus max question length (`500` chars) and conversation history cap (last `4` turns).

---

## 7. Coolify Deployment Specification

- **Container:** Single `python:3.12-slim` image running `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`.
- **Files included in image:** `app/`, `kb/ubqari_kb.sqlite`, and `issues/*/diagram_pages/` (plus `issues/*/cover.*` if present). Raw PDFs, `extracted/`, and legacy large files are excluded via `.dockerignore`.
- **Healthcheck:** `GET /health` verifies SQLite readability and returns HTTP `200` with issue/article counts and AI availability status.
- **Environment Variables (`.env.example`):**
  - `PORT=8000`
  - `AI_PROVIDER=auto`
  - `GEMINI_API_KEY=`
  - `OPENAI_API_KEY=`
  - `OPENAI_BASE_URL=`
  - `AI_MODEL=`
  - `CHAT_RATE_LIMIT_PER_MIN=15`
  - `SITE_TITLE=Ubqari Magazine Knowledge Base`
- **Adding Future Monthly Editions:**
  1. Create `issues/<YYYY-MM>/` with `issue.json`, `extracted/batch_*.json`, and `diagram_pages/*.jpg` (plus optional `cover.jpg`).
  2. Run `python3 scripts/build_kb.py` to rebuild `kb/ubqari_kb.sqlite` (and Markdown exports).
  3. Commit and push to GitHub — Coolify automatically rebuilds and serves the new edition on the Editions Shelf, Search, Compendium, and AI Q&A.

---

## 8. Left to the Builder

- Exact CSS layout breakpoints, subtle Islamic geometric border SVG patterns for typographic covers, and micro-interaction animations.
- Exact mapping of the 8 "Browse by Need" presets to tags/categories/FTS queries based on the November 2025 dataset (designed so they generalize cleanly to future issues).
- Markdown-to-HTML formatting helper for article `body_en` and LLM `answer_md` (safe HTML escaping + clean paragraph/bullet/heading rendering + citation pill hydration).
- Automated test suite (`pytest`) covering `build_kb.py` multi-edition build, SQLite FTS5 search (English + Arabic diacritic-insensitive + Roman Urdu), HTML route rendering, `/health`, and `/api/chat` grounding/rate-limiting/fallback behavior.

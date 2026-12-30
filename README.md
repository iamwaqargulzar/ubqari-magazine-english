# Ubqari Magazine English

**Read Monthly Ubqari (ماہنامہ عبقری) in English: https://ubqari.iamwaqargulzar.com**

An unofficial English translation of Ubqari, the monthly Urdu magazine from Lahore, Pakistan, edited by Hakim Muhammad Tariq Mahmood Majzoobi Chughtai (Sheikh-ul-Wazaif). It is free to read and covers each issue from cover to cover.

## What you can find

- **Wazaif and duas**, with the original Arabic, transliteration and meaning
- **Herbal and home remedies** (totkay), as the magazine printed them
- **Readers' accounts, dreams and Islamic guidance**
- **Topics:** [protection and jinn](https://ubqari.iamwaqargulzar.com/topics/protection), [remedies](https://ubqari.iamwaqargulzar.com/topics/healing), [diabetes](https://ubqari.iamwaqargulzar.com/topics/diabetes), [rizq](https://ubqari.iamwaqargulzar.com/topics/rizq), [marriage and children](https://ubqari.iamwaqargulzar.com/topics/marriage), [durood](https://ubqari.iamwaqargulzar.com/topics/durood)
- **Search** in English, Roman Urdu or Arabic, with or without vowel marks

## Issues in English

| Issue | Articles | Arabic texts | Read |
|---|---|---|---|
| May 2026 (no. 240) | 246 | 164 | [Open](https://ubqari.iamwaqargulzar.com/editions/2026-05/) |
| April 2026 (no. 239) | 198 | 118 | [Open](https://ubqari.iamwaqargulzar.com/editions/2026-04/) |
| March 2026 (no. 238) | 191 | 125 | [Open](https://ubqari.iamwaqargulzar.com/editions/2026-03/) |
| January 2026 (no. 236) | 176 | 103 | [Open](https://ubqari.iamwaqargulzar.com/editions/2026-01/) |
| December 2025 (no. 235) | 144 | 77 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-12/) |
| November 2025 (no. 234), Special Issue on Jinn | 230 | 100 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-11/) |
| October 2025 (no. 233) | 151 | 77 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-10/) |
| September 2025 (no. 232) | 164 | 87 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-09/) |
| August 2025 (no. 231) | 172 | 84 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-08/) |
| July 2025 (no. 230) | 172 | 81 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-07/) |
| June 2025 (no. 229) | 174 | 87 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-06/) |
| May 2025 (no. 228) | 179 | 91 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-05/) |
| April 2025 (no. 227) | 168 | 99 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-04/) |
| March 2025 (no. 226) | 176 | 81 | [Open](https://ubqari.iamwaqargulzar.com/editions/2025-03/) |

## Common questions

**Is this the official Ubqari website?** No. The official website is [ubqari.org](https://www.ubqari.org). All rights in the original magazine, its text and its page scans belong to Idara Ubqari.

**How accurate is it?** The translation was made from page scans with the help of AI and has not been proofread line by line. Check amounts and numbers of recitations against the printed magazine. The Arabic is kept as printed, and misprints that were checked against a source are shown beside the corrected text.

**Are the remedies medical advice?** No. They are traditional remedies as printed. Speak to a doctor first.

**Found a mistake?** [Open an issue](https://github.com/iamwaqargulzar/ubqari-magazine-english/issues) with the month and page number.

---

# For developers

## Running Locally

```bash
uv venv --python 3.12
uv pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Then open **http://localhost:8000** in your browser.

- To enable AI summaries in **Ask Ubqari AI** (`/ask`), export `GEMINI_API_KEY` or `OPENAI_API_KEY` (see `.env.example`). Without a key, Ask Ubqari gracefully falls back to ranked SQLite FTS5 matches + verified verbatim Arabic cards.
- CLI search also works anytime:
  ```bash
  .venv/bin/python scripts/search_kb.py "chronic cough"
  .venv/bin/python scripts/search_kb.py "يا قهار"
  ```
- Run the test suite:
  ```bash
  .venv/bin/pytest -v
  ```

## Publishing

Push to `main`. GitHub Actions (`.github/workflows/publish.yml`) runs the tests, builds the site with `scripts/build_static.py` and publishes it on GitHub Pages. To look at the build on your own computer, run the same script; it writes `_site/` (git-ignored) and stops if any internal link is broken.

Search and the Arabic filters run in the browser. Ask is left out because it needs a server for the AI key. Only this public build can be listed by search engines (`app/templates/_seo.html`, `sitemap.xml`, `robots.txt`, `llms.txt`); the Python server stays `noindex`. Links start at `/`, so the site must sit at the root of a domain or subdomain.

## Deploying on Coolify (Single Container)

1. Only needed if you want the Ask page, which GitHub Pages cannot run.
2. In Coolify → **New Resource → Public Repository** → choose **Dockerfile** build pack.
3. Configure Environment Variables (optional, see `.env.example`):
   - `GEMINI_API_KEY` (or `OPENAI_API_KEY`) for grounded AI Q&A
   - `CHAT_RATE_LIMIT_PER_MIN=15`
4. Coolify automatically uses the built-in `/health` check and exposes port `8000` with HTTPS.
5. Search engine indexing is disabled by default (`robots.txt` + `noindex, nofollow`).

## Adding Future Monthly Editions

1. Create a folder `issues/<YYYY-MM>/` containing:
   - `issue.json` (follow `issues/2025-11/issue.json`)
   - `extracted/batch_*.json` (per-page structured extractions; write plain-text page notes and convert them with `scripts/pages_to_batch.py`)
   - `diagram_pages/page_XX.jpg` (optional high-res Naqsh scans)
   - `cover.jpg` (optional front cover scan; otherwise a plain typographic cover is drawn)
   When the magazine misprints an Arabic text, keep `arabic` exactly as printed and add the fix to the same block. The site then shows both versions, and the build stops if a printed word is not found exactly once or no source is given:
   ```json
   "corrections": [{"printed": "بِدَنُوِّى", "correct": "بِدُنُوِّكَ"}],
   "correction_source": "Kitab al-Azamah, vol. 5, p. 1694"
   ```
   Only add a correction you have checked against the source book, the Quran text or clear grammar.
2. Rebuild the unified SQLite FTS5 database and Markdown vault:
   ```bash
   .venv/bin/python scripts/build_kb.py
   ```
3. Add the month to the table above, commit and push `main`. The site updates itself.

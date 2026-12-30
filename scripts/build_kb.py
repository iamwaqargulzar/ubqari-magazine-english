#!/usr/bin/env python3
"""
Build the multi-edition structured Ubqari Magazine Knowledge Base
from issues/<issue_id>/issue.json + extracted/batch_*.json + diagram_pages/.

Outputs under <repo>/kb/:
  - ubqari_kb.sqlite       (Multi-edition SQLite + FTS5 searchable database)
  - articles/<slug>.md     (Markdown vault; flat for 1 issue, <issue_id>/<slug>.md when multi)
  - INDEX.md               (Master Table of Contents)
  - arabic_compendium.md   (All unique Arabic texts + transliteration + meaning)
  - margin_notes.md        (Preserved margin tips & notices)
"""

from __future__ import annotations

import glob
import json
import os
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.text_norm import normalize_arabic  # noqa: E402

CATEGORY_LABELS = {
    "wazifa": "Wazaif, Duas & Spiritual Practices",
    "herbal_remedy": "Herbal & Unani Remedies (Totkay)",
    "spiritual_account": "Spiritual Accounts & Jinn Chronicles",
    "guidance": "Islamic Guidance & Teachings",
    "editorial": "Editorial (Haal-e-Dil)",
    "qa_dreams": "Dreams & Reader Q&A",
    "veterinary_remedy": "Livestock & Veterinary Remedies",
    "reader_testimonial": "Reader Testimonials",
    "charity_notice": "Charity & Community Notices",
    "cover": "Front Cover & Highlights",
    "toc": "Table of Contents",
    "misc": "Schedules & Reference",
}


def slugify(text: str, max_len: int = 64) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "entry").lower()).strip("-")
    if len(s) > max_len:
        s = s[:max_len].rstrip("-")
    return s or "entry"


def clean_body_seam(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\s*\[(?:Continues|Continued)[^\]]*\]\s*$", "", text.strip(), flags=re.I)
    text = re.sub(r"^\s*\[(?:Continues|Continued)[^\]]*\]\s*", "", text.strip(), flags=re.I)
    return text.strip()


def clean_title(title: str) -> str:
    if not title:
        return ""
    t = re.sub(r"^\[Continued\]\s*", "", title.strip(), flags=re.I)
    t = re.sub(r"\s*\(Continued[^)]*\)\s*$", "", t, flags=re.I)
    t = re.sub(r"\s*—\s*Continued\s*$", "", t, flags=re.I)
    return t.strip()


def apply_corrections(block: dict) -> dict:
    """Keep `arabic` as printed and derive the corrected text from the listed misprints."""
    # NFC puts stacked vowel marks in one order, so words typed differently still match.
    nfc = lambda s: unicodedata.normalize("NFC", s.strip())  # noqa: E731
    corrections = [{k: nfc(c[k]) for k in ("printed", "correct")} for c in block.get("corrections") or []]
    printed = text = nfc(block["arabic"]) if corrections else block["arabic"].strip()
    if corrections and not block.get("correction_source"):
        raise ValueError(f"corrections need a correction_source: {text[:60]}")
    for c in corrections:
        if text.count(c["printed"]) != 1:
            raise ValueError(f"misprint {c['printed']!r} must occur exactly once in: {text[:60]}")
        text = text.replace(c["printed"], c["correct"])
    return {
        "arabic": printed,
        "corrections": corrections,
        "correction_source": block.get("correction_source") or "",
        "arabic_corrected": text if corrections else "",
    }


def correction_lines(ab: dict) -> list:
    if not ab["corrections"]:
        return []
    changed = "; ".join(f"{c['printed']} → {c['correct']}" for c in ab["corrections"])
    return ["", f"**Corrected:** {ab['arabic_corrected']}", "", f"- **Misprints (printed → correct):** {changed}", f"- **Checked against:** {ab['correction_source']}"]


def dedupe_arabic_blocks(blocks: list) -> list:
    seen = set()
    out = []
    for b in blocks:
        key = re.sub(r"\s+", " ", (b.get("arabic") or "").strip())
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "type": b.get("type") or "phrase",
                "reference": b.get("reference"),
                "arabic": (b.get("arabic") or "").strip(),
                "transliteration": (b.get("transliteration") or "").strip(),
                "translation_en": (b.get("translation_en") or "").strip(),
                **apply_corrections(b),
            }
        )
    return out


def dedupe_key_terms(terms: list) -> list:
    seen = set()
    out = []
    for t in terms:
        if not isinstance(t, dict):
            continue
        key = (
            (t.get("roman_ur") or "").strip().lower(),
            (t.get("term_en") or "").strip().lower(),
        )
        if not any(key) or key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "term_en": (t.get("term_en") or "").strip(),
                "roman_ur": (t.get("roman_ur") or "").strip(),
                "urdu": (t.get("urdu") or "").strip(),
            }
        )
    return out


def fmt_pages(nums: list) -> str:
    nums = [n for n in nums if n is not None]
    if not nums:
        return "—"
    if len(nums) == 1:
        return str(nums[0])
    return f"{nums[0]}–{nums[-1]}"


def discover_issues(issues_dir: Path) -> list[tuple[Path, dict]]:
    found = []
    if not issues_dir.exists():
        return found
    for meta_path in sorted(issues_dir.glob("*/issue.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        found.append((meta_path.parent, meta))
    found.sort(key=lambda pair: pair[1].get("sort_date", pair[1]["issue_id"]), reverse=True)
    return found


def load_issue_pages(issue_dir: Path) -> list:
    files = sorted(glob.glob(str(issue_dir / "extracted" / "batch_*.json")))
    pages = []
    for f in files:
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh)
            pages.extend(data.get("pages") or [])
    pages.sort(key=lambda p: p["pdf_page"])
    return pages


def resolve_diagram_images(issue_dir: Path, pdf_pages: list[int], has_visual_diagram: bool) -> list[str]:
    if not has_visual_diagram:
        return []
    diag_dir = issue_dir / "diagram_pages"
    if not diag_dir.exists():
        return []
    images = []
    for pp in pdf_pages:
        fname = f"page_{pp:02d}.jpg"
        if (diag_dir / fname).is_file() and fname not in images:
            images.append(fname)
    return images


def stitch_issue_articles(issue_dir: Path, meta: dict, pages: list) -> tuple[list, list, list]:
    issue_id = meta["issue_id"]
    id_prefix = meta.get("id_prefix") or issue_id.replace("-", "")
    cross_seams = set(meta.get("cross_batch_continuations") or [])

    stitched = []
    margin_notes = []
    ads_skipped = []
    open_article = None

    for page in pages:
        pdf_p = page["pdf_page"]
        mag_p = page.get("mag_page")
        for mn in page.get("margin_notes") or []:
            text = mn if isinstance(mn, str) else json.dumps(mn, ensure_ascii=False)
            if text.strip():
                margin_notes.append(
                    {
                        "issue_id": issue_id,
                        "pdf_page": pdf_p,
                        "mag_page": mag_p,
                        "note": text.strip(),
                    }
                )
        for ad in page.get("ads_skipped") or []:
            if isinstance(ad, str) and ad.strip():
                ads_skipped.append({"issue_id": issue_id, "pdf_page": pdf_p, "mag_page": mag_p, "ad": ad.strip()})

        entries = page.get("entries") or []
        for idx, e in enumerate(entries):
            is_cont = bool(e.get("continuation_from_prev_page"))
            if e.get("entry_id") in cross_seams and open_article is not None:
                is_cont = True

            if is_cont and open_article is not None and idx == 0:
                if pdf_p not in open_article["pdf_pages"]:
                    open_article["pdf_pages"].append(pdf_p)
                if mag_p is not None and mag_p not in open_article["mag_pages"]:
                    open_article["mag_pages"].append(mag_p)
                open_article["source_entry_ids"].append(e["entry_id"])

                body_part = clean_body_seam(e.get("body_en", ""))
                if body_part:
                    open_article["body_en"] = open_article["body_en"].rstrip() + "\n\n" + body_part

                if e.get("summary_en") and len(open_article["summary_en"]) < 140:
                    open_article["summary_en"] = (
                        open_article["summary_en"].rstrip(".") + ". " + e["summary_en"].strip()
                    )

                if not open_article.get("author") and e.get("author"):
                    open_article["author"] = e["author"]

                open_article["tags"] = sorted(
                    set(open_article["tags"]) | {t.strip().lower() for t in (e.get("tags") or []) if t}
                )
                open_article["arabic_blocks"] = dedupe_arabic_blocks(
                    open_article["arabic_blocks"] + (e.get("arabic_blocks") or [])
                )
                open_article["key_terms"] = dedupe_key_terms(
                    open_article["key_terms"] + (e.get("key_terms") or [])
                )
                if e.get("has_visual_diagram"):
                    open_article["has_visual_diagram"] = True
                    note = e.get("visual_diagram_note")
                    if note:
                        open_article["visual_diagram_notes"].append(f"Mag p.{mag_p} (PDF p.{pdf_p}): {note}")

                if not e.get("continues_to_next_page"):
                    open_article = None
                continue

            if open_article is not None:
                open_article = None

            art_num = len(stitched) + 1
            art = {
                "article_num": art_num,
                "id": f"{id_prefix}_{art_num:03d}",
                "issue_id": issue_id,
                "issue_label": f"{meta['month_label']} (Issue #{meta['issue_number']})",
                "source_entry_ids": [e["entry_id"]],
                "pdf_pages": [pdf_p],
                "mag_pages": [mag_p] if mag_p is not None else [],
                "title_en": clean_title(e.get("title_en") or "Untitled Entry"),
                "title_ur": (e.get("title_ur") or "").strip(),
                "title_roman_ur": (e.get("title_roman_ur") or "").strip(),
                "author": e.get("author"),
                "category": e.get("category") or "misc",
                "tags": sorted({t.strip().lower() for t in (e.get("tags") or []) if t}),
                "summary_en": (e.get("summary_en") or "").strip(),
                "body_en": clean_body_seam(e.get("body_en") or ""),
                "arabic_blocks": dedupe_arabic_blocks(e.get("arabic_blocks") or []),
                "key_terms": dedupe_key_terms(e.get("key_terms") or []),
                "has_visual_diagram": bool(e.get("has_visual_diagram")),
                "visual_diagram_notes": (
                    [f"Mag p.{mag_p} (PDF p.{pdf_p}): {e['visual_diagram_note']}"]
                    if e.get("has_visual_diagram") and e.get("visual_diagram_note")
                    else []
                ),
            }
            art["slug"] = f"{art_num:03d}-{slugify(art['title_en'])}"
            stitched.append(art)

            if e.get("continues_to_next_page"):
                open_article = art

    for art in stitched:
        art["diagram_images"] = resolve_diagram_images(issue_dir, art["pdf_pages"], art["has_visual_diagram"])

    return stitched, margin_notes, ads_skipped


def _extract_arabic_normalized(*texts: str) -> str:
    combined = "\n".join(t for t in texts if t)
    return normalize_arabic(combined)


def build_sqlite(kb_dir: Path, issue_records: list[dict], all_articles: list[dict], all_margin_notes: list[dict]) -> Path:
    db_path = kb_dir / "ubqari_kb.sqlite"
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE issues (
            issue_id TEXT PRIMARY KEY,
            issue_number INTEGER,
            volume INTEGER,
            number INTEGER,
            month_label TEXT NOT NULL,
            sort_date TEXT NOT NULL,
            hijri TEXT,
            theme_en TEXT,
            theme_ur TEXT,
            source_url TEXT,
            pdf_pages INTEGER,
            article_count INTEGER DEFAULT 0,
            arabic_count INTEGER DEFAULT 0,
            diagram_count INTEGER DEFAULT 0,
            margin_note_count INTEGER DEFAULT 0,
            cover_image TEXT
        );

        CREATE TABLE articles (
            id TEXT PRIMARY KEY,
            issue_id TEXT NOT NULL,
            article_num INTEGER NOT NULL,
            slug TEXT NOT NULL,
            issue TEXT NOT NULL,
            mag_pages TEXT,
            pdf_pages TEXT,
            pdf_pages_json TEXT NOT NULL,
            category TEXT NOT NULL,
            author TEXT,
            title_en TEXT NOT NULL,
            title_ur TEXT,
            title_roman_ur TEXT,
            summary_en TEXT,
            body_en TEXT NOT NULL,
            tags TEXT,
            tags_json TEXT NOT NULL,
            has_visual_diagram INTEGER DEFAULT 0,
            visual_diagram_notes TEXT,
            visual_diagram_notes_json TEXT NOT NULL,
            diagram_images_json TEXT NOT NULL,
            UNIQUE(issue_id, slug),
            FOREIGN KEY(issue_id) REFERENCES issues(issue_id)
        );

        CREATE INDEX idx_articles_issue_num ON articles(issue_id, article_num);
        CREATE INDEX idx_articles_category ON articles(category);

        CREATE TABLE arabic_blocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id TEXT NOT NULL,
            issue_id TEXT NOT NULL,
            type TEXT,
            reference TEXT,
            arabic TEXT NOT NULL,
            transliteration TEXT,
            translation_en TEXT,
            arabic_corrected TEXT,
            corrections_json TEXT,
            correction_source TEXT,
            FOREIGN KEY(article_id) REFERENCES articles(id),
            FOREIGN KEY(issue_id) REFERENCES issues(issue_id)
        );

        CREATE INDEX idx_arabic_article ON arabic_blocks(article_id);
        CREATE INDEX idx_arabic_issue ON arabic_blocks(issue_id);

        CREATE TABLE key_terms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id TEXT NOT NULL,
            term_en TEXT,
            roman_ur TEXT,
            urdu TEXT,
            FOREIGN KEY(article_id) REFERENCES articles(id)
        );

        CREATE INDEX idx_terms_article ON key_terms(article_id);

        CREATE TABLE margin_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            issue_id TEXT NOT NULL,
            mag_page INTEGER,
            pdf_page INTEGER,
            note TEXT NOT NULL,
            FOREIGN KEY(issue_id) REFERENCES issues(issue_id)
        );

        CREATE INDEX idx_margin_issue ON margin_notes(issue_id, pdf_page);

        CREATE VIRTUAL TABLE kb_fts USING fts5(
            article_id UNINDEXED,
            issue_id UNINDEXED,
            category,
            title_en,
            title_roman_ur,
            title_ur,
            summary_en,
            body_en,
            arabic_text,
            transliterations,
            tags,
            terms,
            normalized_ar
        );
        """
    )

    for rec in issue_records:
        cur.execute(
            """INSERT INTO issues VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                rec["issue_id"],
                rec["issue_number"],
                rec["volume"],
                rec["number"],
                rec["month_label"],
                rec["sort_date"],
                rec["hijri"],
                rec["theme_en"],
                rec["theme_ur"],
                rec["source_url"],
                rec["pdf_pages"],
                rec["article_count"],
                rec["arabic_count"],
                rec["diagram_count"],
                rec["margin_note_count"],
                rec["cover_image"],
            ),
        )

    for a in all_articles:
        cur.execute(
            """INSERT INTO articles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                a["id"],
                a["issue_id"],
                a["article_num"],
                a["slug"],
                a["issue_label"],
                fmt_pages(a["mag_pages"]),
                fmt_pages(a["pdf_pages"]),
                json.dumps(a["pdf_pages"]),
                a["category"],
                a["author"],
                a["title_en"],
                a["title_ur"],
                a["title_roman_ur"],
                a["summary_en"],
                a["body_en"],
                ", ".join(a["tags"]),
                json.dumps(a["tags"], ensure_ascii=False),
                1 if a["has_visual_diagram"] else 0,
                "\n".join(a["visual_diagram_notes"]),
                json.dumps(a["visual_diagram_notes"], ensure_ascii=False),
                json.dumps(a["diagram_images"], ensure_ascii=False),
            ),
        )
        for ab in a["arabic_blocks"]:
            cur.execute(
                """INSERT INTO arabic_blocks (article_id, issue_id, type, reference, arabic, transliteration, translation_en,
                                              arabic_corrected, corrections_json, correction_source)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    a["id"],
                    a["issue_id"],
                    ab["type"],
                    ab.get("reference"),
                    ab["arabic"],
                    ab["transliteration"],
                    ab["translation_en"],
                    ab["arabic_corrected"],
                    json.dumps(ab["corrections"], ensure_ascii=False),
                    ab["correction_source"],
                ),
            )
        for kt in a["key_terms"]:
            cur.execute(
                "INSERT INTO key_terms (article_id, term_en, roman_ur, urdu) VALUES (?,?,?,?)",
                (a["id"], kt["term_en"], kt["roman_ur"], kt["urdu"]),
            )

        arabic_raw = "\n".join(ab["arabic"] for ab in a["arabic_blocks"])
        terms_raw = " ".join(f"{kt['term_en']} {kt['roman_ur']} {kt['urdu']}" for kt in a["key_terms"])
        normalized_ar = _extract_arabic_normalized(
            a["title_ur"], arabic_raw, "\n".join(ab["arabic_corrected"] for ab in a["arabic_blocks"]), terms_raw, a["body_en"])
        cur.execute(
            "INSERT INTO kb_fts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                a["id"],
                a["issue_id"],
                a["category"],
                a["title_en"],
                a["title_roman_ur"],
                a["title_ur"],
                a["summary_en"],
                a["body_en"],
                arabic_raw,
                "\n".join(ab["transliteration"] for ab in a["arabic_blocks"]),
                " ".join(a["tags"]),
                terms_raw,
                normalized_ar,
            ),
        )

    for mn in all_margin_notes:
        cur.execute(
            "INSERT INTO margin_notes (issue_id, mag_page, pdf_page, note) VALUES (?,?,?,?)",
            (mn["issue_id"], mn["mag_page"], mn["pdf_page"], mn["note"]),
        )

    conn.commit()
    conn.close()
    return db_path


def write_markdown_exports(
    kb_dir: Path,
    issue_records: list[dict],
    all_articles: list[dict],
    all_margin_notes: list[dict],
) -> int:
    articles_dir = kb_dir / "articles"
    articles_dir.mkdir(parents=True, exist_ok=True)
    multi = len(issue_records) > 1

    for old in articles_dir.rglob("*.md"):
        old.unlink()

    for art in all_articles:
        target_dir = articles_dir / art["issue_id"] if multi else articles_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / f"{art['slug']}.md"
        tags_yaml = ", ".join(json.dumps(t, ensure_ascii=False) for t in art["tags"])
        fm = [
            "---",
            f"id: {art['id']}",
            f"issue_id: {art['issue_id']}",
            f"issue: {json.dumps(art['issue_label'], ensure_ascii=False)}",
            f"title_en: {json.dumps(art['title_en'], ensure_ascii=False)}",
            f"title_ur: {json.dumps(art['title_ur'], ensure_ascii=False)}",
            f"title_roman_ur: {json.dumps(art['title_roman_ur'], ensure_ascii=False)}",
            f"category: {art['category']}",
            f"author: {json.dumps(art['author'], ensure_ascii=False)}",
            f"mag_pages: {json.dumps(art['mag_pages'])}",
            f"pdf_pages: {json.dumps(art['pdf_pages'])}",
            f"has_visual_diagram: {'true' if art['has_visual_diagram'] else 'false'}",
            f"arabic_blocks_count: {len(art['arabic_blocks'])}",
            f"tags: [{tags_yaml}]",
            "---",
            "",
            f"# {art['title_en']}",
            "",
        ]
        if art["title_ur"]:
            fm.append(f"**Urdu Title:** {art['title_ur']}")
        if art["title_roman_ur"]:
            fm.append(f"**Roman Urdu:** *{art['title_roman_ur']}*")
        meta_bits = [
            f"**Category:** {CATEGORY_LABELS.get(art['category'], art['category'])}",
            f"**Magazine Page:** {fmt_pages(art['mag_pages'])} (PDF p. {fmt_pages(art['pdf_pages'])})",
        ]
        if art["author"]:
            meta_bits.append(f"**Author / Source:** {art['author']}")
        fm.append(" | ".join(meta_bits))
        fm.append("")

        if art["summary_en"]:
            fm.append(f"> **Summary:** {art['summary_en']}")
            fm.append("")

        if art["arabic_blocks"]:
            fm.append("## Arabic Texts, Transliterations & Translations")
            fm.append("")
            for i, ab in enumerate(art["arabic_blocks"], 1):
                ref_str = f" — *{ab['reference']}*" if ab.get("reference") else ""
                fm.append(f"### {i}. {ab['type'].replace('_', ' ').title()}{ref_str}")
                fm.append("")
                fm.append(f"> {ab['arabic']}")
                fm.extend(correction_lines(ab))
                fm.append("")
                fm.append(f"- **Transliteration:** *{ab['transliteration']}*")
                fm.append(f"- **English Meaning:** {ab['translation_en']}")
                fm.append("")

        fm.append("## Full English Translation")
        fm.append("")
        fm.append(art["body_en"])
        fm.append("")

        if art["has_visual_diagram"]:
            fm.append("## Visual Diagram / Naqsh Reference")
            fm.append("")
            for note in art["visual_diagram_notes"]:
                fm.append(f"- {note}")
            for fname in art["diagram_images"]:
                fm.append(f"- Source page scan: `issues/{art['issue_id']}/diagram_pages/{fname}`")
            fm.append("")

        if art["key_terms"]:
            fm.append("## Key Urdu & Spiritual Terms Glossary")
            fm.append("")
            fm.append("| English | Roman Urdu | Urdu |")
            fm.append("|---|---|---|")
            for kt in art["key_terms"]:
                fm.append(f"| {kt['term_en']} | *{kt['roman_ur']}* | {kt['urdu']} |")
            fm.append("")

        path.write_text("\n".join(fm), encoding="utf-8")

    # Build Arabic Compendium markdown
    comp = {}
    for art in all_articles:
        rel_link = f"articles/{art['issue_id']}/{art['slug']}.md" if multi else f"articles/{art['slug']}.md"
        for ab in art["arabic_blocks"]:
            norm = re.sub(r"\s+", " ", ab["arabic"]).strip()
            if norm not in comp:
                comp[norm] = {
                    "type": ab["type"],
                    "reference": ab.get("reference"),
                    "arabic": ab["arabic"],
                    "transliteration": ab["transliteration"],
                    "translation_en": ab["translation_en"],
                    "arabic_corrected": ab["arabic_corrected"],
                    "corrections": ab["corrections"],
                    "correction_source": ab["correction_source"],
                    "sources": [],
                }
            comp[norm]["sources"].append(
                {
                    "issue_label": art["issue_label"],
                    "rel_link": rel_link,
                    "title_en": art["title_en"],
                    "mag_pages": fmt_pages(art["mag_pages"]),
                }
            )
            if not comp[norm]["reference"] and ab.get("reference"):
                comp[norm]["reference"] = ab["reference"]

    comp_items = list(comp.values())
    comp_lines = [
        "# Arabic Compendium — Ubqari Magazine Knowledge Base",
        "",
        f"Total unique Arabic verses, duas, wazaif, Asma-ul-Husna, and Durood preserved verbatim with diacritics: **{len(comp_items)}**.",
        "",
    ]
    by_type = defaultdict(list)
    for it in comp_items:
        by_type[it["type"]].append(it)
    for t in ["quran_verse", "dua", "wazifa", "asma_ul_husna", "durood", "hadith", "phrase"]:
        group = by_type.get(t, [])
        if not group:
            continue
        comp_lines.append(f"## {t.replace('_', ' ').title()} ({len(group)})")
        comp_lines.append("")
        for idx, it in enumerate(group, 1):
            ref = f" ({it['reference']})" if it.get("reference") else ""
            comp_lines.append(f"### {idx}.{ref}")
            comp_lines.append("")
            comp_lines.append(f"> {it['arabic']}")
            comp_lines.extend(correction_lines(it))
            comp_lines.append("")
            comp_lines.append(f"- **Transliteration:** *{it['transliteration']}*")
            comp_lines.append(f"- **Meaning:** {it['translation_en']}")
            srcs = "; ".join(
                f"[{s['title_en']}]({s['rel_link']}) ({s['issue_label']}, Mag p. {s['mag_pages']})"
                for s in it["sources"]
            )
            comp_lines.append(f"- **Appears in:** {srcs}")
            comp_lines.append("")
    (kb_dir / "arabic_compendium.md").write_text("\n".join(comp_lines), encoding="utf-8")

    # Master INDEX.md
    cats = Counter(a["category"] for a in all_articles)
    idx_lines = [
        "# Ubqari Magazine Knowledge Base — Master Index",
        "",
        f"**Editions Loaded:** {len(issue_records)} | **Total Articles:** {len(all_articles)} | **Unique Arabic Texts:** {len(comp_items)}",
        "",
        "## Editions",
        "",
    ]
    for rec in issue_records:
        idx_lines.append(
            f"- **{rec['month_label']} (Issue #{rec['issue_number']})** — *{rec['theme_en']}* ({rec['article_count']} articles, {rec['arabic_count']} unique Arabic texts)"
        )
    idx_lines.extend(["", "## Category Breakdown", "", "| Category | Count |", "|---|---|"])
    for c, cnt in cats.most_common():
        idx_lines.append(f"| {CATEGORY_LABELS.get(c, c)} (`{c}`) | {cnt} |")
    idx_lines.append("")
    (kb_dir / "INDEX.md").write_text("\n".join(idx_lines), encoding="utf-8")

    # Margin notes
    mlines = ["# Margin Tips & Event Notices", "", f"Total preserved margin notes: **{len(all_margin_notes)}**", ""]
    for mn in all_margin_notes:
        mlines.append(f"- **[{mn['issue_id']}] Mag p. {mn['mag_page']} (PDF p. {mn['pdf_page']}):** {mn['note']}")
    (kb_dir / "margin_notes.md").write_text("\n".join(mlines), encoding="utf-8")

    return len(comp_items)


def build_all(base_dir: Path | None = None) -> dict:
    root = Path(base_dir) if base_dir else REPO_ROOT
    issues_dir = root / "issues"
    kb_dir = root / "kb"
    kb_dir.mkdir(parents=True, exist_ok=True)

    discovered = discover_issues(issues_dir)
    issue_records = []
    all_articles = []
    all_margin_notes = []
    total_ads = 0

    for issue_dir, meta in discovered:
        pages = load_issue_pages(issue_dir)
        articles, margin_notes, ads_skipped = stitch_issue_articles(issue_dir, meta, pages)
        unique_ar = {
            re.sub(r"\s+", " ", ab["arabic"]).strip()
            for a in articles
            for ab in a["arabic_blocks"]
        }
        cover = meta.get("cover_image")
        if cover and not (issue_dir / cover).is_file():
            cover = None

        issue_records.append(
            {
                "issue_id": meta["issue_id"],
                "issue_number": meta.get("issue_number"),
                "volume": meta.get("volume"),
                "number": meta.get("number"),
                "month_label": meta["month_label"],
                "sort_date": meta.get("sort_date", meta["issue_id"]),
                "hijri": meta.get("hijri"),
                "theme_en": meta.get("theme_en"),
                "theme_ur": meta.get("theme_ur"),
                "source_url": meta.get("source_url"),
                "pdf_pages": meta.get("pdf_pages") or len(pages),
                "article_count": len(articles),
                "arabic_count": len(unique_ar),
                "diagram_count": sum(1 for a in articles if a["has_visual_diagram"]),
                "margin_note_count": len(margin_notes),
                "cover_image": cover,
            }
        )
        all_articles.extend(articles)
        all_margin_notes.extend(margin_notes)
        total_ads += len(ads_skipped)

    db_path = build_sqlite(kb_dir, issue_records, all_articles, all_margin_notes)
    unique_arabic_total = write_markdown_exports(kb_dir, issue_records, all_articles, all_margin_notes)

    return {
        "issues": len(issue_records),
        "articles": len(all_articles),
        "unique_arabic": unique_arabic_total,
        "diagram_articles": sum(1 for a in all_articles if a["has_visual_diagram"]),
        "margin_notes": len(all_margin_notes),
        "ads_skipped": total_ads,
        "db_path": str(db_path),
    }


def main():
    stats = build_all()
    print("BUILD COMPLETE!")
    for k, v in stats.items():
        if k != "db_path":
            print(f"  {k}: {v}")
    db_size_kb = os.path.getsize(stats["db_path"]) / 1024
    print(f"  SQLite size: {db_size_kb:.1f} KB")


if __name__ == "__main__":
    main()

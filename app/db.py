"""Read-only SQLite + FTS5 query layer for the multi-edition Ubqari Knowledge Base."""

from __future__ import annotations

from contextlib import contextmanager
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from app.formatting import render_prose_html
from app.text_norm import normalize_arabic

CATEGORY_LABELS: dict[str, str] = {
    "wazifa": "Wazaif, Duas & Spiritual Practices",
    "herbal_remedy": "Herbal & Unani Remedies",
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

CATEGORY_SHORT: dict[str, str] = {
    "wazifa": "Wazaif & Duas",
    "herbal_remedy": "Herbal Remedies",
    "spiritual_account": "Jinn Chronicles",
    "guidance": "Guidance",
    "editorial": "Haal-e-Dil",
    "qa_dreams": "Dreams & Q&A",
    "veterinary_remedy": "Veterinary",
    "reader_testimonial": "Testimonials",
    "charity_notice": "Charity",
    "cover": "Cover",
    "toc": "Contents",
    "misc": "Reference",
}

ARABIC_TYPE_LABELS: dict[str, str] = {
    "quran_verse": "Qur'anic Verses",
    "dua": "Duas & Supplications",
    "wazifa": "Wazaif & Litanies",
    "asma_ul_husna": "Asma-ul-Husna",
    "durood": "Durood Shareef",
    "hadith": "Hadith Quotes",
    "phrase": "Sacred Phrases",
}

NEED_PRESETS: list[dict[str, Any]] = [
    {
        "key": "protection",
        "label": "Protection & Jinn",
        "subtitle": "Magic, evil eye, & safety at home",
        "icon": "shield",
        "fts_terms": ["protection", "jinn", "black_magic", "sihr", "magic", "aaseb", "possession", "ayat_ul_kursi"],
        "categories": [],
        "diagrams_only": False,
    },
    {
        "key": "healing",
        "label": "Healing & Remedies",
        "subtitle": "Cough, cold, skin, & Unani totkay",
        "icon": "leaf",
        "fts_terms": [],
        "categories": ["herbal_remedy"],
        "diagrams_only": False,
    },
    {
        "key": "diabetes",
        "label": "Diabetes & Blood Sugar",
        "subtitle": "Sugar remedies & wazaif",
        "icon": "droplet",
        "fts_terms": ["diabetes", "sugar", "kortumma"],
        "categories": [],
        "diagrams_only": False,
    },
    {
        "key": "rizq",
        "label": "Rizq & Sustenance",
        "subtitle": "Wealth, debt relief, & home barakah",
        "icon": "sun",
        "fts_terms": ["rizq", "sustenance", "wealth", "livelihood", "debt", "business", "barakat"],
        "categories": [],
        "diagrams_only": False,
    },
    {
        "key": "marriage",
        "label": "Marriage & Children",
        "subtitle": "Family harmony, ease in nikah, & fertility",
        "icon": "heart",
        "fts_terms": ["marriage", "infertility", "childless", "children", "childbirth", "domestic"],
        "categories": [],
        "diagrams_only": False,
    },
    {
        "key": "durood",
        "label": "Durood & Peace",
        "subtitle": "Deliverance from worry & tranquility",
        "icon": "spark",
        "fts_terms": ["durood", "peace", "tranquility", "istikhara", "salawat"],
        "categories": [],
        "diagrams_only": False,
    },
    {
        "key": "naqsh",
        "label": "Naqsh & Scans",
        "subtitle": "Verified original diagram pages",
        "icon": "grid",
        "fts_terms": [],
        "categories": [],
        "diagrams_only": True,
    },
    {
        "key": "dreams",
        "label": "Dreams & Guidance",
        "subtitle": "Interpretations & reader Q&A",
        "icon": "moon",
        "fts_terms": [],
        "categories": ["qa_dreams", "guidance"],
        "diagrams_only": False,
    },
]

_NEED_BY_KEY = {n["key"]: n for n in NEED_PRESETS}
_TOKEN_RE = re.compile(r"[^\w\u0600-\u06FF]+")
_FTS_RESERVED = {"and", "or", "not", "near"}


def sanitize_fts_tokens(query: str) -> list[str]:
    """Extract clean, normalized FTS5-safe tokens from user text."""
    if not query or not query.strip():
        return []
    norm = normalize_arabic(query)
    raw_tokens = [t.strip() for t in _TOKEN_RE.split(norm) if t.strip()]
    tokens = []
    for t in raw_tokens:
        low = t.lower()
        if low in _FTS_RESERVED and len(raw_tokens) > 1:
            continue
        if len(t) == 1 and t.isascii():
            continue
        if t not in tokens:
            tokens.append(t)
    return tokens


def _fts_expr(tokens: list[str], op: str = "AND") -> str:
    quoted = ['"' + t.replace('"', '""') + '"' for t in tokens]
    if not quoted:
        return ""
    if op == "OR":
        return " OR ".join(quoted)
    return " ".join(quoted)


def _arabic_dict(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["corrections"] = json.loads(d.pop("corrections_json") or "[]")
    return d


class KBStore:
    """Read-only SQLite data access layer for the Ubqari Knowledge Base."""

    def __init__(self, db_path: Path, issues_dir: Path):
        self.db_path = Path(db_path)
        self.issues_dir = Path(issues_dir)

    def _open_connection(self) -> sqlite3.Connection:
        uri = f"file:{self.db_path.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    @contextmanager
    def _connect(self):
        conn = self._open_connection()
        try:
            yield conn
        finally:
            conn.close()

    def _hydrate_article_summary(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["tags_list"] = json.loads(d.get("tags_json") or "[]")
        d["pdf_pages_list"] = json.loads(d.get("pdf_pages_json") or "[]")
        d["visual_diagram_notes_list"] = json.loads(d.get("visual_diagram_notes_json") or "[]")
        diag_files = json.loads(d.get("diagram_images_json") or "[]")
        d["diagram_images"] = diag_files
        d["diagram_urls"] = [f"/diagrams/{d['issue_id']}/{fn}" for fn in diag_files]
        d["category_label"] = CATEGORY_LABELS.get(d["category"], d["category"])
        d["category_short"] = CATEGORY_SHORT.get(d["category"], d["category"])
        d["url"] = f"/editions/{d['issue_id']}/{d['slug']}"
        d["is_medical"] = d["category"] in ("herbal_remedy", "veterinary_remedy")
        return d

    def health_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            issues = conn.execute("SELECT COUNT(*) FROM issues").fetchone()[0]
            articles = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
            arabic_blocks = conn.execute("SELECT COUNT(*) FROM arabic_blocks").fetchone()[0]
        return {"issues": issues, "articles": articles, "arabic_blocks": arabic_blocks}

    def list_issues(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM issues ORDER BY sort_date DESC, issue_id DESC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["cover_url"] = (
                f"/issues-media/{d['issue_id']}/{d['cover_image']}" if d.get("cover_image") else None
            )
            d["url"] = f"/editions/{d['issue_id']}"
            out.append(d)
        return out

    def get_issue(self, issue_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM issues WHERE issue_id = ?", (issue_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["cover_url"] = f"/issues-media/{d['issue_id']}/{d['cover_image']}" if d.get("cover_image") else None
        d["url"] = f"/editions/{d['issue_id']}"
        return d

    def get_issue_categories(self, issue_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT category, COUNT(*) AS cnt
                   FROM articles WHERE issue_id = ?
                   GROUP BY category ORDER BY cnt DESC""",
                (issue_id,),
            ).fetchall()
        return [
            {
                "key": r["category"],
                "label": CATEGORY_LABELS.get(r["category"], r["category"]),
                "short": CATEGORY_SHORT.get(r["category"], r["category"]),
                "count": r["cnt"],
            }
            for r in rows
        ]

    def get_issue_articles(
        self, issue_id: str, category: str | None = None, diagrams_only: bool = False
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT a.*,
                   (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count
            FROM articles a
            WHERE a.issue_id = ?
        """
        params: list[Any] = [issue_id]
        if category:
            sql += " AND a.category = ?"
            params.append(category)
        if diagrams_only:
            sql += " AND a.has_visual_diagram = 1"
        sql += " ORDER BY a.article_num ASC"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._hydrate_article_summary(r) for r in rows]

    def get_issue_margin_notes(self, issue_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM margin_notes WHERE issue_id = ? ORDER BY pdf_page ASC, id ASC",
                (issue_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_issue_pages(self, issue_id: str) -> list[dict[str, Any]]:
        """Assemble every physical magazine page (1..pdf_pages) for the two-page spread reader."""
        issue = self.get_issue(issue_id)
        if not issue:
            return []

        with self._connect() as conn:
            art_rows = conn.execute(
                "SELECT * FROM articles WHERE issue_id = ? ORDER BY article_num ASC",
                (issue_id,),
            ).fetchall()
            ar_rows = conn.execute(
                "SELECT article_id, type, reference, arabic, transliteration, translation_en, arabic_corrected, corrections_json, correction_source FROM arabic_blocks WHERE issue_id = ? ORDER BY id ASC",
                (issue_id,),
            ).fetchall()
            mn_rows = conn.execute(
                "SELECT mag_page, pdf_page, note FROM margin_notes WHERE issue_id = ? ORDER BY pdf_page ASC, id ASC",
                (issue_id,),
            ).fetchall()

        ar_by_art: dict[str, list[dict[str, Any]]] = {}
        for r in ar_rows:
            ar_by_art.setdefault(r["article_id"], []).append(_arabic_dict(r))

        total_pages = int(issue.get("pdf_pages") or 0)
        pages_map: dict[int, dict[str, Any]] = {}

        def _ensure_page(pp: int) -> dict[str, Any]:
            if pp not in pages_map:
                is_cover = pp == 1
                is_back = total_pages > 1 and pp == total_pages
                mag_num = 0 if is_cover else (None if is_back else pp - 1)
                folio = "Cover" if is_cover else ("Back" if is_back else f"{mag_num:02d}")
                pages_map[pp] = {
                    "pdf_page": pp,
                    "mag_page": mag_num,
                    "folio": folio,
                    "is_cover": is_cover,
                    "is_back_cover": is_back,
                    "articles": [],
                    "continuations": [],
                    "margin_notes": [],
                    "diagram_urls": [],
                }
            return pages_map[pp]

        for pp in range(1, total_pages + 1):
            _ensure_page(pp)

        for r in art_rows:
            art = self._hydrate_article_summary(r)
            pdf_pages = art["pdf_pages_list"] or []
            if not pdf_pages:
                continue
            start_pp = int(pdf_pages[0])
            art_payload = {
                "id": art["id"],
                "article_num": art["article_num"],
                "slug": art["slug"],
                "url": art["url"],
                "category": art["category"],
                "category_short": art["category_short"],
                "category_label": art["category_label"],
                "author": art["author"],
                "mag_pages": art["mag_pages"],
                "title_en": art["title_en"],
                "title_ur": art["title_ur"],
                "title_roman_ur": art["title_roman_ur"],
                "summary_en": art["summary_en"],
                "body_html": render_prose_html(art["body_en"]),
                "is_medical": art["is_medical"],
                "arabic_blocks": ar_by_art.get(art["id"], []),
                "diagram_urls": art["diagram_urls"],
                "visual_diagram_notes": art["visual_diagram_notes_list"],
                "spans_pages": len(pdf_pages) > 1,
            }
            p_start = _ensure_page(start_pp)
            p_start["articles"].append(art_payload)

            # Attach verified diagram scan files to the exact physical PDF page they belong to
            for fname in art["diagram_images"]:
                m = re.match(r"page_(\d+)\.", fname)
                target_pp = int(m.group(1)) if m else start_pp
                url = f"/diagrams/{issue_id}/{fname}"
                target_page = _ensure_page(target_pp)
                if url not in target_page["diagram_urls"]:
                    target_page["diagram_urls"].append(url)

            # Record continuations on subsequent pages spanned by multi-page articles
            for cont_pp in pdf_pages[1:]:
                p_cont = _ensure_page(int(cont_pp))
                p_cont["continuations"].append(
                    {
                        "id": art["id"],
                        "title_en": art["title_en"],
                        "url": art["url"],
                        "category_short": art["category_short"],
                        "started_mag_page": p_start["folio"],
                        "started_pdf_page": start_pp,
                        "summary_en": art["summary_en"],
                    }
                )

        for mn in mn_rows:
            pp = int(mn["pdf_page"])
            _ensure_page(pp)["margin_notes"].append(mn["note"])

        return [pages_map[pp] for pp in sorted(pages_map.keys())]

    def get_featured_articles(self, issue_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            editorial = conn.execute(
                """SELECT a.*, (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count
                   FROM articles a WHERE a.issue_id = ? AND a.category = 'editorial'
                   ORDER BY a.article_num ASC LIMIT 1""",
                (issue_id,),
            ).fetchone()
            cover = conn.execute(
                "SELECT * FROM articles WHERE issue_id = ? AND category = 'cover' LIMIT 1",
                (issue_id,),
            ).fetchone()
            wazaif = conn.execute(
                """SELECT a.*, (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count
                   FROM articles a WHERE a.issue_id = ? AND a.category = 'wazifa'
                   ORDER BY (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) DESC, a.article_num ASC
                   LIMIT 3""",
                (issue_id,),
            ).fetchall()
            herbal = conn.execute(
                """SELECT a.*, (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count
                   FROM articles a WHERE a.issue_id = ? AND a.category = 'herbal_remedy'
                   ORDER BY length(a.body_en) DESC LIMIT 3""",
                (issue_id,),
            ).fetchall()
            accounts = conn.execute(
                """SELECT a.*, (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count
                   FROM articles a WHERE a.issue_id = ? AND a.category = 'spiritual_account'
                   ORDER BY length(a.summary_en) DESC, a.article_num ASC LIMIT 2""",
                (issue_id,),
            ).fetchall()
            diagrams = conn.execute(
                """SELECT a.*, (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count
                   FROM articles a WHERE a.issue_id = ? AND a.has_visual_diagram = 1
                   ORDER BY a.article_num ASC LIMIT 3""",
                (issue_id,),
            ).fetchall()

        highlights: list[str] = []
        if cover and cover["body_en"]:
            for line in cover["body_en"].splitlines():
                m = re.match(r"^\s*\d+\.\s+(.+)$", line)
                if m:
                    highlights.append(m.group(1).strip())
                if len(highlights) >= 5:
                    break

        return {
            "highlights": highlights,
            "editorial": self._hydrate_article_summary(editorial) if editorial else None,
            "wazaif": [self._hydrate_article_summary(r) for r in wazaif],
            "herbal": [self._hydrate_article_summary(r) for r in herbal],
            "accounts": [self._hydrate_article_summary(r) for r in accounts],
            "diagrams": [self._hydrate_article_summary(r) for r in diagrams],
        }

    def _hydrate_full_article(self, conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
        art = self._hydrate_article_summary(row)
        issue_row = conn.execute("SELECT * FROM issues WHERE issue_id = ?", (art["issue_id"],)).fetchone()
        art["issue_meta"] = dict(issue_row) if issue_row else {"issue_id": art["issue_id"], "month_label": art["issue"]}
        art["issue"] = art["issue_meta"]

        art["arabic_blocks"] = [
            _arabic_dict(r)
            for r in conn.execute(
                "SELECT id, type, reference, arabic, transliteration, translation_en, arabic_corrected, corrections_json, correction_source FROM arabic_blocks WHERE article_id = ? ORDER BY id ASC",
                (art["id"],),
            ).fetchall()
        ]
        art["key_terms"] = [
            dict(r)
            for r in conn.execute(
                "SELECT term_en, roman_ur, urdu FROM key_terms WHERE article_id = ? ORDER BY id ASC",
                (art["id"],),
            ).fetchall()
        ]
        prev_row = conn.execute(
            """SELECT id, issue_id, article_num, slug, title_en, mag_pages
               FROM articles WHERE issue_id = ? AND article_num < ?
               ORDER BY article_num DESC LIMIT 1""",
            (art["issue_id"], art["article_num"]),
        ).fetchone()
        next_row = conn.execute(
            """SELECT id, issue_id, article_num, slug, title_en, mag_pages
               FROM articles WHERE issue_id = ? AND article_num > ?
               ORDER BY article_num ASC LIMIT 1""",
            (art["issue_id"], art["article_num"]),
        ).fetchone()
        art["prev_article"] = (
            {**dict(prev_row), "url": f"/editions/{prev_row['issue_id']}/{prev_row['slug']}"} if prev_row else None
        )
        art["next_article"] = (
            {**dict(next_row), "url": f"/editions/{next_row['issue_id']}/{next_row['slug']}"} if next_row else None
        )
        return art

    def get_article_by_slug(self, issue_id: str, slug: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM articles WHERE issue_id = ? AND slug = ?",
                (issue_id, slug),
            ).fetchone()
            if not row:
                return None
            return self._hydrate_full_article(conn, row)

    def get_article_by_id(self, article_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
            if not row:
                return None
            return self._hydrate_full_article(conn, row)

    def get_articles_by_ids(self, article_ids: list[str]) -> list[dict[str, Any]]:
        clean = [aid.strip() for aid in article_ids if aid and aid.strip()][:100]
        if not clean:
            return []
        placeholders = ",".join("?" for _ in clean)
        with self._connect() as conn:
            rows = conn.execute(
                f"""SELECT a.*,
                           (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count,
                           i.month_label
                    FROM articles a
                    JOIN issues i ON i.issue_id = a.issue_id
                    WHERE a.id IN ({placeholders})""",
                clean,
            ).fetchall()
        by_id = {r["id"]: self._hydrate_article_summary(r) for r in rows}
        return [by_id[aid] for aid in clean if aid in by_id]

    def _run_search(
        self,
        conn: sqlite3.Connection,
        fts_match: str | None,
        issue_id: str | None,
        category: str | None,
        need_preset: dict[str, Any] | None,
        limit: int,
        offset: int,
    ) -> tuple[int, list[dict[str, Any]]]:
        where_clauses: list[str] = []
        params: list[Any] = []
        use_fts = bool(fts_match)

        need_fts = ""
        if need_preset:
            if need_preset["diagrams_only"]:
                where_clauses.append("a.has_visual_diagram = 1")
            if need_preset["categories"]:
                ph = ",".join("?" for _ in need_preset["categories"])
                where_clauses.append(f"a.category IN ({ph})")
                params.extend(need_preset["categories"])
            if need_preset["fts_terms"]:
                need_fts = _fts_expr(need_preset["fts_terms"], op="OR")

        combined_fts: str | None = None
        if fts_match and need_fts:
            combined_fts = f"({fts_match}) AND ({need_fts})"
            use_fts = True
        elif fts_match:
            combined_fts = fts_match
            use_fts = True
        elif need_fts:
            combined_fts = need_fts
            use_fts = True

        if issue_id:
            where_clauses.append("a.issue_id = ?")
            params.append(issue_id)
        if category:
            where_clauses.append("a.category = ?")
            params.append(category)

        if use_fts and combined_fts:
            where_clauses.insert(0, "kb_fts MATCH ?")
            params.insert(0, combined_fts)
            where_sql = " AND ".join(where_clauses)
            count_sql = f"""
                SELECT COUNT(*) FROM kb_fts
                JOIN articles a ON a.id = kb_fts.article_id
                WHERE {where_sql}
            """
            select_sql = f"""
                SELECT a.*,
                       i.month_label,
                       (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count,
                       snippet(kb_fts, 7, '[[', ']]', '…', 26) AS raw_snippet
                FROM kb_fts
                JOIN articles a ON a.id = kb_fts.article_id
                JOIN issues i ON i.issue_id = a.issue_id
                WHERE {where_sql}
                ORDER BY bm25(kb_fts, 0.0, 0.0, 1.0, 5.0, 3.0, 2.0, 3.0, 1.0, 4.0, 3.0, 4.0, 2.0, 2.5)
                LIMIT ? OFFSET ?
            """
        else:
            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
            count_sql = f"SELECT COUNT(*) FROM articles a {where_sql}"
            select_sql = f"""
                SELECT a.*,
                       i.month_label,
                       (SELECT COUNT(*) FROM arabic_blocks ab WHERE ab.article_id = a.id) AS arabic_count,
                       '' AS raw_snippet
                FROM articles a
                JOIN issues i ON i.issue_id = a.issue_id
                {where_sql}
                ORDER BY i.sort_date DESC, a.article_num ASC
                LIMIT ? OFFSET ?
            """

        total = conn.execute(count_sql, params).fetchone()[0]
        rows = conn.execute(select_sql, [*params, limit, offset]).fetchall()
        items = [self._hydrate_article_summary(r) for r in rows]
        return total, items

    def search(
        self,
        query: str = "",
        issue_id: str | None = None,
        category: str | None = None,
        need: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        clean_q = (query or "").strip()
        tokens = sanitize_fts_tokens(clean_q)
        need_preset = _NEED_BY_KEY.get(need or "") if need else None
        clean_issue = issue_id.strip() if issue_id and issue_id.strip() else None
        clean_cat = category.strip() if category and category.strip() else None

        if clean_q and not tokens:
            return {
                "total": 0,
                "items": [],
                "query": clean_q,
                "issue_id": clean_issue,
                "category": clean_cat,
                "need": need_preset["key"] if need_preset else None,
                "need_label": need_preset["label"] if need_preset else None,
                "limit": limit,
                "offset": offset,
            }

        with self._connect() as conn:
            if tokens:
                and_expr = _fts_expr(tokens, op="AND")
                total, items = self._run_search(conn, and_expr, clean_issue, clean_cat, need_preset, limit, offset)
                if total == 0 and len(tokens) > 1:
                    or_expr = _fts_expr(tokens, op="OR")
                    total, items = self._run_search(conn, or_expr, clean_issue, clean_cat, need_preset, limit, offset)
            else:
                total, items = self._run_search(conn, None, clean_issue, clean_cat, need_preset, limit, offset)

        return {
            "total": total,
            "items": items,
            "query": clean_q,
            "issue_id": clean_issue,
            "category": clean_cat,
            "need": need_preset["key"] if need_preset else None,
            "need_label": need_preset["label"] if need_preset else None,
            "limit": limit,
            "offset": offset,
        }

    def list_needs(self, issue_id: str | None = None) -> list[dict[str, Any]]:
        out = []
        with self._connect() as conn:
            for preset in NEED_PRESETS:
                total, _ = self._run_search(conn, None, issue_id, None, preset, limit=1, offset=0)
                out.append({**preset, "count": total})
        return out

    def list_compendium(
        self, query: str = "", block_type: str | None = None, issue_id: str | None = None
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT ab.type, ab.reference, ab.arabic, ab.transliteration, ab.translation_en,
                   ab.arabic_corrected, ab.corrections_json, ab.correction_source,
                   a.id AS article_id, a.issue_id, a.slug, a.title_en, a.mag_pages, i.month_label
            FROM arabic_blocks ab
            JOIN articles a ON a.id = ab.article_id
            JOIN issues i ON i.issue_id = a.issue_id
            WHERE 1=1
        """
        params: list[Any] = []
        if block_type:
            sql += " AND ab.type = ?"
            params.append(block_type)
        if issue_id:
            sql += " AND ab.issue_id = ?"
            params.append(issue_id)
        sql += " ORDER BY i.sort_date DESC, a.article_num ASC, ab.id ASC"

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        grouped: dict[str, dict[str, Any]] = {}
        for r in rows:
            key = re.sub(r"\s+", " ", r["arabic"]).strip()
            if key not in grouped:
                grouped[key] = {
                    "type": r["type"] or "phrase",
                    "type_label": ARABIC_TYPE_LABELS.get(r["type"] or "phrase", r["type"] or "Phrase"),
                    "reference": r["reference"],
                    "arabic": r["arabic"],
                    "transliteration": r["transliteration"] or "",
                    "translation_en": r["translation_en"] or "",
                    "arabic_corrected": r["arabic_corrected"] or "",
                    "corrections": json.loads(r["corrections_json"] or "[]"),
                    "correction_source": r["correction_source"] or "",
                    "sources": [],
                }
            if not grouped[key]["reference"] and r["reference"]:
                grouped[key]["reference"] = r["reference"]
            src = {
                "article_id": r["article_id"],
                "issue_id": r["issue_id"],
                "month_label": r["month_label"],
                "slug": r["slug"],
                "title_en": r["title_en"],
                "mag_pages": r["mag_pages"],
                "url": f"/editions/{r['issue_id']}/{r['slug']}",
            }
            if all(s["article_id"] != src["article_id"] for s in grouped[key]["sources"]):
                grouped[key]["sources"].append(src)

        items = list(grouped.values())
        q_norm = normalize_arabic(query).lower()
        if q_norm:
            tokens = [t for t in _TOKEN_RE.split(q_norm) if t]
            filtered = []
            for it in items:
                hay = normalize_arabic(
                    " ".join(
                        [
                            it["arabic"],
                            it["arabic_corrected"],
                            it["transliteration"],
                            it["translation_en"],
                            it.get("reference") or "",
                            " ".join(s["title_en"] for s in it["sources"]),
                        ]
                    )
                ).lower()
                if all(tok in hay for tok in tokens):
                    filtered.append(it)
            items = filtered

        type_rank = {
            "quran_verse": 0,
            "dua": 1,
            "wazifa": 2,
            "asma_ul_husna": 3,
            "durood": 4,
            "hadith": 5,
            "phrase": 6,
        }
        items.sort(key=lambda it: type_rank.get(it["type"], 9))
        return items

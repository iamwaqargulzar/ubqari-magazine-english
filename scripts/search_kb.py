#!/usr/bin/env python3
"""
Quick CLI full-text search tool over the multi-edition Ubqari Knowledge Base SQLite FTS5 database.
Usage:
  python3 scripts/search_kb.py "chronic cough"
  python3 scripts/search_kb.py --category wazifa "Ayat-ul-Kursi"
  python3 scripts/search_kb.py --issue 2025-11 "يا قهار"
"""
import argparse
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.text_norm import normalize_arabic  # noqa: E402

DB_PATH = REPO_ROOT / "kb" / "ubqari_kb.sqlite"


def main():
    ap = argparse.ArgumentParser(description="Search Ubqari Knowledge Base (FTS5)")
    ap.add_argument("query", help="Search query (English, Arabic, Transliteration, or Roman Urdu)")
    ap.add_argument("--issue", "-i", help="Optional edition filter (e.g. 2025-11)")
    ap.add_argument("--category", "-c", help="Optional category filter (e.g. wazifa, herbal_remedy)")
    ap.add_argument("--limit", "-n", type=int, default=10, help="Max results")
    ap.add_argument("--raw", action="store_true", help="Pass raw FTS5 MATCH syntax directly")
    args = ap.parse_args()

    fts_query = args.query
    if not args.raw:
        norm = normalize_arabic(args.query)
        tokens = [t.replace('"', '""') for t in norm.split() if t.strip()]
        fts_query = " ".join(f'"{t}"' for t in tokens)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    sql = """
        SELECT a.id, a.issue_id, a.issue, a.slug, a.category, a.mag_pages,
               a.title_en, a.title_roman_ur, a.summary_en,
               snippet(kb_fts, 7, '[', ']', '...', 24) AS match_snippet
        FROM kb_fts
        JOIN articles a ON a.id = kb_fts.article_id
        WHERE kb_fts MATCH ?
    """
    params = [fts_query]
    if args.issue:
        sql += " AND a.issue_id = ?"
        params.append(args.issue)
    if args.category:
        sql += " AND a.category = ?"
        params.append(args.category)
    sql += " ORDER BY bm25(kb_fts) LIMIT ?"
    params.append(args.limit)

    rows = conn.execute(sql, params).fetchall()
    conn.close()
    if not rows:
        print("No matches found.")
        return
    print(f"Found {len(rows)} match(es) for {args.query!r}:\n")
    for i, r in enumerate(rows, 1):
        print(f"{i}. [{r['issue_id']} | {r['category']}] {r['title_en']} (Mag p. {r['mag_pages']})")
        if r["title_roman_ur"]:
            print(f"   Roman Urdu: {r['title_roman_ur']}")
        if r["summary_en"]:
            print(f"   Summary: {r['summary_en']}")
        if r["match_snippet"]:
            print(f"   Match: {r['match_snippet']}")
        print()


if __name__ == "__main__":
    main()

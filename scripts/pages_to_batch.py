#!/usr/bin/env python3
"""Turn plain-text page notes into issues/<id>/extracted/batch_NN.json.

    python scripts/pages_to_batch.py notes.txt issues/2025-12/extracted/batch_01.json

Notes format (one key per line; `|` separates fields):

    === 4 content                      PDF page, page type (magazine page = PDF page - 1)
    margin: text                       repeatable
    ad: text                           repeatable
    @@ English title | Urdu title | Roman Urdu title
    cat: herbal_remedy
    author: Name                       optional
    tags: cough, honey
    flow: prev next                    optional: continues from the previous / onto the next page
    sum: one-line summary
    ar: type | reference | arabic | transliteration | meaning       repeatable
    fix: printed | correct | source    repeatable, belongs to the last `ar:`
    term: English | Roman Urdu | Urdu  repeatable
    diagram: description of the naqsh  optional
    body:
    free text up to the next @@ or ===
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

CATEGORIES = {
    "cover", "toc", "editorial", "misc", "wazifa", "herbal_remedy", "veterinary_remedy", "spiritual_account",
    "reader_testimonial", "guidance", "charity_notice", "qa_dreams",
}
AR_TYPES = {"quran_verse", "dua", "wazifa", "asma_ul_husna", "durood", "hadith", "phrase"}


def _fields(value: str, n: int, where: str) -> list[str]:
    parts = [p.strip() for p in value.split("|")]
    if len(parts) != n:
        raise ValueError(f"{where}: expected {n} fields, got {len(parts)}: {value[:80]}")
    return parts


def parse_notes(text: str) -> list[dict]:
    pages: list[dict] = []
    entry: dict | None = None
    in_body = False
    for num, line in enumerate(text.splitlines(), 1):
        where = f"line {num}"
        if line.startswith("=== "):
            pdf, kind = line[4:].split()
            pages.append(
                {"pdf_page": int(pdf), "mag_page": int(pdf) - 1, "page_type": kind, "margin_notes": [], "ads_skipped": [], "entries": []}
            )
            entry, in_body = None, False
        elif line.startswith("@@ "):
            page = pages[-1]
            en, ur, roman = _fields(line[3:], 3, where)
            entry = {
                "entry_id": f"p{page['mag_page']:02d}_e{len(page['entries']) + 1:02d}",
                "continuation_from_prev_page": False, "continues_to_next_page": False,
                "title_en": en, "title_ur": ur, "title_roman_ur": roman, "author": None, "category": "",
                "tags": [], "summary_en": "", "body_en": "", "arabic_blocks": [], "key_terms": [],
                "has_visual_diagram": False, "visual_diagram_note": None,
            }
            page["entries"].append(entry)
            in_body = False
        elif in_body:
            entry["body_en"] += line + "\n"
        elif line.strip():
            m = re.match(r"(\w+):\s*(.*)", line)
            if not m:
                raise ValueError(f"{where}: cannot read {line[:80]!r}")
            key, value = m.groups()
            if key in ("margin", "ad"):
                pages[-1]["margin_notes" if key == "margin" else "ads_skipped"].append(value)
            elif entry is None:
                raise ValueError(f"{where}: {key} outside an entry")
            elif key == "body":
                in_body = True
            elif key == "cat":
                if value not in CATEGORIES:
                    raise ValueError(f"{where}: unknown category {value!r}")
                entry["category"] = value
            elif key == "author":
                entry["author"] = value
            elif key == "sum":
                entry["summary_en"] = value
            elif key == "tags":
                entry["tags"] = [t.strip().replace(" ", "_") for t in value.split(",") if t.strip()]
            elif key == "flow":
                entry["continuation_from_prev_page"] = "prev" in value.split()
                entry["continues_to_next_page"] = "next" in value.split()
            elif key == "ar":
                kind, ref, arabic, translit, meaning = _fields(value, 5, where)
                if kind not in AR_TYPES:
                    raise ValueError(f"{where}: unknown Arabic type {kind!r}")
                entry["arabic_blocks"].append(
                    {"type": kind, "reference": ref or None, "arabic": arabic, "transliteration": translit, "translation_en": meaning}
                )
            elif key == "fix":
                printed, correct, source = _fields(value, 3, where)
                block = entry["arabic_blocks"][-1]
                block.setdefault("corrections", []).append({"printed": printed, "correct": correct})
                block["correction_source"] = source
            elif key == "term":
                en, roman, ur = _fields(value, 3, where)
                entry["key_terms"].append({"term_en": en, "roman_ur": roman, "urdu": ur})
            elif key == "diagram":
                entry["has_visual_diagram"], entry["visual_diagram_note"] = True, value
            else:
                raise ValueError(f"{where}: unknown key {key!r}")
    for page in pages:
        for e in page["entries"]:
            e["body_en"] = e["body_en"].strip()
            for need in ("category", "summary_en", "body_en"):
                if not e[need]:
                    raise ValueError(f"{e['entry_id']} has no {need}")
    return pages


if __name__ == "__main__":
    src, dest = Path(sys.argv[1]), Path(sys.argv[2])
    pages = parse_notes(src.read_text(encoding="utf-8"))
    data = {"batch_id": dest.stem, "pdf_pages": [p["pdf_page"] for p in pages], "pages": pages}
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(dest, data["pdf_pages"], sum(len(p["entries"]) for p in pages), "entries")

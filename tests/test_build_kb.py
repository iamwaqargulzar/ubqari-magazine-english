import pytest
import json
import sqlite3
from pathlib import Path


def test_normalize_arabic_strips_tashkeel_and_normalizes_variants():
    from app.text_norm import normalize_arabic

    assert normalize_arabic("يَا قَهَّارُ") == normalize_arabic("يا قهار")
    assert normalize_arabic("إِيَّاكَ نَعْبُدُ") == normalize_arabic("اياك نعبد")
    assert normalize_arabic("هُوَ الشَّافِي") == normalize_arabic("هو الشافي")
    assert normalize_arabic("صَلَاةٌ") == normalize_arabic("صلاه")


def _write_synthetic_issue(base_dir: Path, issue_id: str, issue_num: int, sort_date: str, with_diagram: bool = False):
    issue_dir = base_dir / "issues" / issue_id
    (issue_dir / "extracted").mkdir(parents=True, exist_ok=True)
    (issue_dir / "diagram_pages").mkdir(parents=True, exist_ok=True)
    if with_diagram:
        (issue_dir / "diagram_pages" / "page_19.jpg").write_bytes(b"\xff\xd8\xff\xd9")

    meta = {
        "issue_id": issue_id,
        "id_prefix": issue_id.replace("-", ""),
        "issue_number": issue_num,
        "volume": 20,
        "number": 5,
        "month_label": f"Issue {issue_id}",
        "sort_date": sort_date,
        "hijri": "1447 AH",
        "theme_en": "Test Theme",
        "theme_ur": "ٹیسٹ",
        "source_url": "https://example.com",
        "pdf_pages": 20,
        "cover_image": None,
        "cross_batch_continuations": [],
    }
    (issue_dir / "issue.json").write_text(json.dumps(meta), encoding="utf-8")

    batch = {
        "pages": [
            {
                "pdf_page": 19,
                "mag_page": 18,
                "margin_notes": [f"Margin tip for {issue_id}"],
                "ads_skipped": [],
                "entries": [
                    {
                        "entry_id": "p19_e01",
                        "title_en": "Shared Duplicate Title",
                        "title_ur": "مشترکہ عنوان",
                        "title_roman_ur": "Mushtarka Unwan",
                        "author": "Tester",
                        "category": "wazifa",
                        "tags": ["protection", "asma_ul_husna"],
                        "summary_en": "A verified wazifa.",
                        "body_en": "Recite Ya Qahharu with conviction.",
                        "arabic_blocks": [
                            {
                                "type": "asma_ul_husna",
                                "reference": "Divine Name",
                                "arabic": "يَا قَهَّارُ",
                                "transliteration": "Ya Qahharu",
                                "translation_en": "O Subduer",
                            }
                        ],
                        "key_terms": [
                            {"term_en": "amulet", "roman_ur": "naqsh", "urdu": "نقش"}
                        ],
                        "has_visual_diagram": with_diagram,
                        "visual_diagram_note": "3x3 grid" if with_diagram else None,
                        "continues_to_next_page": with_diagram,
                        "continuation_from_prev_page": False,
                    }
                ],
            }
        ]
    }
    if with_diagram:
        batch["pages"].append(
            {
                "pdf_page": 20,
                "mag_page": 19,
                "margin_notes": [],
                "ads_skipped": [],
                "entries": [
                    {
                        "entry_id": "p20_e01",
                        "title_en": "Shared Duplicate Title (Continued)",
                        "category": "wazifa",
                        "body_en": "Continuation text on page 20 without diagram file.",
                        "continues_to_next_page": False,
                        "continuation_from_prev_page": True,
                    }
                ],
            }
        )
    (issue_dir / "extracted" / "batch_01.json").write_text(json.dumps(batch, ensure_ascii=False), encoding="utf-8")


def test_build_all_supports_multiple_editions_duplicate_slugs_and_verified_diagrams(tmp_path):
    from app.text_norm import normalize_arabic
    from scripts.build_kb import build_all

    _write_synthetic_issue(tmp_path, "2025-11", 234, "2025-11-01", with_diagram=True)
    _write_synthetic_issue(tmp_path, "2025-12", 235, "2025-12-01", with_diagram=False)
    stale = tmp_path / "kb" / "articles" / "2025-12" / "001-renamed-article.md"
    stale.parent.mkdir(parents=True)
    stale.write_text("old")

    stats = build_all(base_dir=tmp_path)
    assert not stale.exists()
    assert stats["issues"] == 2
    assert stats["articles"] == 2
    assert stats["margin_notes"] == 2

    conn = sqlite3.connect(tmp_path / "kb" / "ubqari_kb.sqlite")
    conn.row_factory = sqlite3.Row
    issues = conn.execute("SELECT * FROM issues ORDER BY sort_date DESC").fetchall()
    assert [r["issue_id"] for r in issues] == ["2025-12", "2025-11"]

    arts = conn.execute("SELECT * FROM articles ORDER BY issue_id").fetchall()
    assert len(arts) == 2
    assert arts[0]["slug"] == arts[1]["slug"]
    assert json.loads(arts[0]["diagram_images_json"]) == ["page_19.jpg"]
    assert json.loads(arts[1]["diagram_images_json"]) == []

    # Verbatim diacritized Arabic preserved in arabic_blocks
    ab = conn.execute("SELECT arabic FROM arabic_blocks LIMIT 1").fetchone()
    assert ab["arabic"] == "يَا قَهَّارُ"

    # Unvoweled Arabic query matches kb_fts after normalize_arabic
    norm_q = normalize_arabic("يا قهار")
    hits = conn.execute("SELECT article_id FROM kb_fts WHERE kb_fts MATCH ?", (f'"{norm_q}"',)).fetchall()
    assert len(hits) == 2
    conn.close()


def test_build_all_on_real_repo_compiles_november_2025():
    from scripts.build_kb import build_all

    stats = build_all()
    assert stats["issues"] >= 1
    assert stats["articles"] >= 230
    assert stats["diagram_articles"] >= 13
    assert stats["margin_notes"] >= 59


def test_corrections_keep_printed_text_and_derive_corrected_text():


    from scripts.build_kb import apply_corrections

    block = {
        "arabic": "وَمَا لَمْ يَشَاءُ لَمْ يَكُنْ",
        "corrections": [{"printed": "يَشَاءُ", "correct": "يَشَأْ"}],
        "correction_source": "grammar",
    }
    assert apply_corrections(block)["arabic_corrected"] == "وَمَا لَمْ يَشَأْ لَمْ يَكُنْ"
    assert apply_corrections({"arabic": "نص"})["arabic_corrected"] == ""
    for bad in ({"correction_source": ""}, {"corrections": [{"printed": "غائب", "correct": "x"}]}):
        with pytest.raises(ValueError):
            apply_corrections({**block, **bad})


def test_page_notes_become_batch_pages():
    from scripts.pages_to_batch import parse_notes

    notes = """=== 5 content
margin: A tip
@@ Honey for Cough | شہد | Shehad
cat: herbal_remedy
tags: cough, dry cough
flow: next
sum: Honey helps.
ar: phrase | | يَشَاءُ | yasha'u | wills
fix: يَشَاءُ | يَشَأْ | grammar
body:
Take one spoon.

Twice: daily.
"""
    page = parse_notes(notes)[0]
    entry = page["entries"][0]
    assert (page["mag_page"], page["margin_notes"]) == (4, ["A tip"])
    assert entry["entry_id"] == "p04_e01" and entry["continues_to_next_page"]
    assert entry["body_en"] == "Take one spoon.\n\nTwice: daily."
    assert entry["tags"] == ["cough", "dry_cough"]
    assert entry["arabic_blocks"][0]["corrections"] == [{"printed": "يَشَاءُ", "correct": "يَشَأْ"}]
    with pytest.raises(ValueError):
        parse_notes(notes.replace("herbal_remedy", "herbs"))

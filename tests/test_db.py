import pytest


@pytest.fixture
def store():
    from app.config import load_settings
    from app.db import KBStore

    settings = load_settings()
    return KBStore(settings.db_path, settings.issues_dir)


def test_search_matches_english_roman_urdu_and_unvoweled_arabic(store):
    res_ar = store.search("يا قهار")
    assert res_ar["total"] >= 1
    res_en = store.search("chronic cough")
    assert res_en["total"] >= 1
    res_ru = store.search("ajwain")
    assert res_ru["total"] >= 1


def test_search_handles_fts5_special_characters_without_error(store):
    # Blank query lists entries; non-empty operator/punctuation-only queries return 0 matches (not all 230)
    blank = store.search("   ")
    assert blank["total"] >= 230
    for q in ["AND OR NOT * ()", "???", "***"]:
        res = store.search(q)
        assert res["total"] == 0 and res["items"] == []
    for q in ['"cough', "ayat-ul-kursi"]:
        res = store.search(q)
        assert res["total"] >= 1


def test_kb_fts_does_not_double_body_en_or_leak_stripped_arabic_into_snippets(store):
    import sqlite3

    with sqlite3.connect(store.db_path) as conn:
        art_len, fts_len = conn.execute(
            """SELECT length(a.body_en), length(f.body_en)
               FROM articles a JOIN kb_fts f ON f.article_id = a.id
               WHERE a.id = 'nov2025_003'"""
        ).fetchone()
    assert fts_len == art_len

    res = store.search("يا قهار")
    assert res["total"] >= 1
    # Snippet should come from original text, not an appended stripped copy
    for it in res["items"]:
        assert "[[يا]]" not in (it.get("raw_snippet") or "")


def test_kb_store_deterministically_closes_sqlite_connections(store, monkeypatch):
    closed = []
    real_connect = store._open_connection

    class TrackingConn:
        def __init__(self, inner):
            self._inner = inner

        def close(self):
            closed.append(True)
            return self._inner.close()

        def __getattr__(self, name):
            return getattr(self._inner, name)

    monkeypatch.setattr(store, "_open_connection", lambda: TrackingConn(real_connect()))
    store.health_stats()
    assert len(closed) == 1


def test_get_issue_pages_returns_all_68_magazine_pages_with_diagrams_and_continuations(store):
    pages = store.get_issue_pages("2025-11")
    assert len(pages) == 68
    assert pages[0]["pdf_page"] == 1 and pages[0]["is_cover"] is True
    assert pages[-1]["pdf_page"] == 68 and pages[-1]["is_back_cover"] is True
    # Page 19 (Mag p. 18) has diagram page_19.jpg and verbatim Arabic
    p19 = pages[18]
    assert p19["pdf_page"] == 19
    assert "/diagrams/2025-11/page_19.jpg" in p19["diagram_urls"]
    assert any(a["arabic_blocks"] for a in p19["articles"])
    # Continuation-only pages 39 and 42 must still carry their continuing article reference
    assert len(pages[38]["continuations"]) >= 1
    assert len(pages[41]["continuations"]) >= 1


def test_get_article_by_slug_includes_neighbors_and_verified_diagram_urls(store):
    art = store.get_article_by_slug(
        "2025-11",
        "051-a-gift-from-the-jinn-for-difficulties-and-problems-tried-and-tes",
    )
    assert art is not None
    assert art["diagram_urls"] == ["/diagrams/2025-11/page_19.jpg"]
    assert art["prev_article"]["article_num"] == 50
    assert art["next_article"]["article_num"] == 52
    assert len(art["arabic_blocks"]) == 1
    assert art["issue"]["issue_id"] == "2025-11"


def test_needs_and_compendium_return_expected_data(store):
    needs = store.list_needs()
    assert len(needs) == 8
    assert all(n["count"] > 0 for n in needs)
    for n in needs:
        res = store.search(need=n["key"], limit=5)
        assert res["total"] == n["count"]

    comp = store.list_compendium(block_type="quran_verse")
    assert len(comp) >= 25
    comp_ar = store.list_compendium(query="يا قهار")
    assert len(comp_ar) >= 1


def test_formatting_escapes_raw_html_and_hydrates_citations():
    from app.formatting import render_chat_markdown, render_prose_html

    safe = render_prose_html("<script>alert(1)</script>\n\n- Item <b>one</b>")
    assert "<script>" not in safe and "&lt;script&gt;" in safe
    assert "<li>Item &lt;b&gt;one&lt;/b&gt;</li>" in safe

    linked = render_prose_html('(see https://example.com/a?b=1&c=2). "https://example.com/"onclick=x javascript:alert(1)')
    assert 'href="https://example.com/a?b=1&amp;c=2" target' in linked
    assert 'href="https://example.com/" target' in linked
    assert linked.count("<a ") == 2

    chat_html = render_chat_markdown(
        "Try <img src=x onerror=alert(1)> remedy [nov2025_011].",
        {
            "nov2025_011": {
                "issue_id": "2025-11",
                "slug": "011-test",
                "month_label": "November 2025",
                "mag_pages": "4",
                "title_en": "Cold Remedy",
            }
        },
    )
    assert "<img" not in chat_html
    assert 'href="/editions/2025-11/011-test"' in chat_html

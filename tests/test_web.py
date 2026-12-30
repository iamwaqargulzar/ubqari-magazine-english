from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import load_settings


@pytest.fixture
def client():
    from app.main import create_app

    s = replace(load_settings(), gemini_api_key="", openai_api_key="", chat_rate_limit_per_min=30)
    return TestClient(create_app(s))


@pytest.fixture
def client_low_rate_limit():
    from app.main import create_app

    s = replace(load_settings(), gemini_api_key="", openai_api_key="", chat_rate_limit_per_min=1)
    return TestClient(create_app(s))


def test_core_html_pages_render_with_noindex_and_opengraph(client):
    for path in ["/", "/editions", "/editions/2025-11", "/search", "/compendium", "/saved", "/ask"]:
        r = client.get(path)
        assert r.status_code == 200, f"Failed on {path}"
        assert 'content="noindex, nofollow"' in r.text

    r_art = client.get(
        "/editions/2025-11/051-a-gift-from-the-jinn-for-difficulties-and-problems-tried-and-tes"
    )
    assert r_art.status_code == 200
    assert 'property="og:title"' in r_art.text
    assert 'property="og:description"' in r_art.text
    assert "/diagrams/2025-11/page_19.jpg" in r_art.text
    assert "يَا حَافِظُ" in r_art.text


def test_herbal_article_includes_medical_disclaimer_and_canonical_redirect(client):
    r_redir = client.get("/article/nov2025_011", follow_redirects=False)
    assert r_redir.status_code in (302, 307)
    assert r_redir.headers["location"].startswith("/editions/2025-11/011-")

    r_art = client.get(r_redir.headers["location"])
    assert r_art.status_code == 200
    assert "medical" in r_art.text.lower() or "physician" in r_art.text.lower()


def test_robots_health_diagrams_and_path_traversal_protection(client):
    r_rob = client.get("/robots.txt")
    assert r_rob.status_code == 200
    assert "Disallow: /" in r_rob.text

    h = client.get("/health").json()
    assert h["status"] == "ok"
    assert h["issues"] >= 1
    assert h["articles"] >= 230
    assert "ai_enabled" in h

    r_img = client.get("/diagrams/2025-11/page_19.jpg")
    assert r_img.status_code == 200
    assert r_img.headers["content-type"].startswith("image/")

    assert client.get("/diagrams/2025-11/..%2F..%2FREADME.md").status_code in (400, 404)
    assert client.get("/diagrams/2025-11/nonexistent.jpg").status_code == 404
    assert client.get("/issues-media/2025-11/issue.json").status_code in (400, 404)


def test_xff_spoofed_leftmost_ip_cannot_bypass_rate_limit(client_low_rate_limit):
    r1 = client_low_rate_limit.post(
        "/api/chat",
        json={"question": "cold remedy"},
        headers={"X-Forwarded-For": "1.1.1.1, 8.8.8.8"},
    )
    assert r1.status_code == 200
    # Attacker rotates spoofed leftmost IP while proxy appends real client IP 8.8.8.8
    r2 = client_low_rate_limit.post(
        "/api/chat",
        json={"question": "cough"},
        headers={"X-Forwarded-For": "2.2.2.2, 8.8.8.8"},
    )
    assert r2.status_code == 429


def test_saved_page_js_does_not_reattach_click_listener_inside_hydrate():
    from pathlib import Path

    js = (Path(__file__).resolve().parent.parent / "app" / "static" / "app.js").read_text(encoding="utf-8")
    fn_start = js.index("async function hydrateSavedPage()")
    fn_end = js.index("async function initMagazineReader()", fn_start)
    hydrate_body = js[fn_start:fn_end]
    assert "addEventListener" not in hydrate_body


def test_magazine_spread_reader_route_and_pages_api(client):
    r = client.get("/editions/2025-11/read")
    assert r.status_code == 200
    assert 'content="noindex, nofollow"' in r.text
    assert 'id="spread-viewport"' in r.text
    assert "fab-ask" not in r.text

    # Unknown edition returns 404
    assert client.get("/editions/1999-01/read").status_code == 404

    # Magazine pages JSON endpoint serves all 68 pages
    api = client.get("/api/editions/2025-11/pages.json")
    assert api.status_code == 200
    data = api.json()
    assert data["issue"]["issue_id"] == "2025-11"
    assert len(data["pages"]) == 68

    # Home page has no floating AI FAB button and links directly to the Magazine Reader
    home = client.get("/")
    assert home.status_code == 200
    assert "/editions/2025-12/read" in home.text
    assert "fab-ask" not in home.text


def test_404_empty_search_batch_api_and_chat_rate_limit(client_low_rate_limit):
    assert client_low_rate_limit.get("/editions/1999-01").status_code == 404
    assert client_low_rate_limit.get("/editions/2025-11/does-not-exist").status_code == 404
    assert client_low_rate_limit.get("/search").status_code == 200

    b = client_low_rate_limit.get("/api/articles/batch?ids=nov2025_011,unknown_id").json()
    assert len(b["items"]) == 1
    assert b["items"][0]["id"] == "nov2025_011"

    api_s = client_low_rate_limit.get("/api/search?q=cough").json()
    assert api_s["total"] >= 1

    r_bad = client_low_rate_limit.post("/api/chat", json={"question": "   "})
    assert r_bad.status_code == 422

    r1 = client_low_rate_limit.post(
        "/api/chat",
        json={"question": "cold remedy"},
        headers={"X-Forwarded-For": "9.9.9.9"},
    )
    assert r1.status_code == 200
    assert len(r1.json()["citations"]) >= 1

    r2 = client_low_rate_limit.post(
        "/api/chat",
        json={"question": "cough"},
        headers={"X-Forwarded-For": "9.9.9.9"},
    )
    assert r2.status_code == 429


def test_search_snippet_drops_markdown_marks_and_escapes_html():
    from app.formatting import render_snippet_html

    assert render_snippet_html("### Dose - **[[sugar]] `x` <b>") == "Dose - <mark>sugar</mark> x &lt;b&gt;"


def test_misprinted_arabic_shows_corrected_and_printed_versions(client):
    import unicodedata

    html = client.get("/compendium", params={"q": "بدنوك"}).text
    for word in ("بِدُنُوِّكَ", "بِدَنُوِّى"):
        assert f"<mark>{unicodedata.normalize('NFC', word)}</mark>" in html
    assert "As the magazine printed it" in html

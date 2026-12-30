import json
import re


def test_static_site_has_every_page_and_no_server_only_links(tmp_path):
    from app.config import load_settings
    from app.db import KBStore
    from scripts.build_static import build_static

    (tmp_path / "old.html").write_text("old")
    build_static(tmp_path)  # stops on any broken internal link

    assert not (tmp_path / "old.html").exists() and (tmp_path / "topics" / "rizq.html").is_file()
    cfg = load_settings()
    store = KBStore(cfg.db_path, cfg.issues_dir)
    index = json.loads((tmp_path / "search-index.json").read_text())
    assert len(index) == store.health_stats()["articles"]
    for art in index:
        assert (tmp_path / f"{art['url'].strip('/')}.html").is_file()
    for issue in store.list_issues():
        folder = tmp_path / "editions" / issue["issue_id"]
        assert (folder / "index.html").is_file() and (folder / "section-all.html").is_file()
        assert (tmp_path / "api" / "editions" / issue["issue_id"] / "pages.json").is_file()
    for page in tmp_path.rglob("*.html"):
        text = page.read_text()
        assert 'href="/ask' not in text and "?section=" not in text, page

    # Every listed page names itself, describes itself, and has valid structured data without gaps.
    listed = re.findall(r"<loc>https://ubqari[^/]+(/[^<]*)</loc>", (tmp_path / "sitemap.xml").read_text())
    assert len(listed) == len(set(listed)) > len(index)
    for path in listed:
        name = path.strip("/")
        file = tmp_path / f"{name}.html"
        text = (file if file.is_file() else tmp_path / name / "index.html").read_text()
        assert f'<link rel="canonical" href="https://ubqari.iamwaqargulzar.com{path}"' in text, path
        assert 'content="index, follow' in text and 'property="og:image" content="https://' in text, path
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)[1])
        assert data["@graph"] and ": null" not in json.dumps(data) and '.comNone' not in text, path
    for name in ("search", "saved", "404"):
        assert 'content="noindex, follow"' in (tmp_path / f"{name}.html").read_text()
    assert "Disallow" not in (tmp_path / "robots.txt").read_text()

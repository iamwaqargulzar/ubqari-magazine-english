import asyncio
from dataclasses import replace

import httpx
import pytest

from app.config import load_settings
from app.db import KBStore


@pytest.fixture
def store():
    s = load_settings()
    return KBStore(s.db_path, s.issues_dir)


@pytest.fixture
def settings_no_key():
    s = load_settings()
    return replace(s, ai_provider="auto", gemini_api_key="", openai_api_key="", chat_rate_limit_per_min=15)


def test_expand_query_strips_stopwords_and_adds_bilingual_synonyms():
    from app.chat import expand_query

    q = expand_query("Please tell me any totka for sugar and khansi")
    tokens = q.lower().split()
    assert "diabetes" in tokens
    assert "cough" in tokens
    assert "please" not in tokens


def test_rate_limiter_enforces_sliding_window():
    from app.chat import RateLimiter

    rl = RateLimiter(max_per_minute=2)
    assert rl.allow("1.2.3.4", now=100.0) is True
    assert rl.allow("1.2.3.4", now=110.0) is True
    assert rl.allow("1.2.3.4", now=120.0) is False
    assert rl.allow("1.2.3.4", now=161.0) is True
    assert rl.allow("5.6.7.8", now=120.0) is True


def test_chat_degrades_gracefully_without_api_key(store, settings_no_key):
    from app.chat import ChatService

    svc = ChatService(store, settings_no_key)
    res = asyncio.run(svc.ask("remedy for stubborn winter cold mustard oil"))
    assert res["ai_enabled"] is False
    assert res["provider"] is None
    assert len(res["citations"]) >= 1
    assert res["has_medical_content"] is True
    assert res["verbatim_arabic"]
    for block in res["verbatim_arabic"]:
        stored = store.get_article_by_id(block["article_id"])["arabic_blocks"]
        assert block["arabic"] in [b["arabic"] for b in stored]


def test_chat_gemini_and_openai_grounding_attaches_verbatim_arabic_from_sqlite(store, settings_no_key):
    from app.chat import ChatService

    # Gemini mock
    def gemini_handler(request: httpx.Request) -> httpx.Response:
        assert "generativelanguage.googleapis.com" in str(request.url)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": "For itching and skin rashes, see the 3x3 Asma-ul-Husna Naqsh [nov2025_051]. Recite the verified Arabic card shown below."
                                }
                            ]
                        }
                    }
                ]
            },
        )

    gemini_settings = replace(settings_no_key, ai_provider="gemini", gemini_api_key="test-gem-key")
    gemini_client = httpx.AsyncClient(transport=httpx.MockTransport(gemini_handler))
    svc_gem = ChatService(store, gemini_settings, http_client=gemini_client)
    res_gem = asyncio.run(svc_gem.ask("wazifa or naqsh for itching skin rash", issue_id="2025-11"))
    assert res_gem["ai_enabled"] is True
    assert res_gem["provider"] == "gemini"
    assert 'href="/editions/2025-11/051-' in res_gem["answer_html"]
    assert any("يَا حَافِظُ" in b["arabic"] for b in res_gem["verbatim_arabic"])

    # OpenAI mock
    def openai_handler(request: httpx.Request) -> httpx.Response:
        assert "/chat/completions" in str(request.url)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": "The magazine shares a tested itching naqsh [nov2025_051]."
                        }
                    }
                ]
            },
        )

    openai_settings = replace(settings_no_key, ai_provider="openai", openai_api_key="test-oa-key")
    openai_client = httpx.AsyncClient(transport=httpx.MockTransport(openai_handler))
    svc_oa = ChatService(store, openai_settings, http_client=openai_client)
    res_oa = asyncio.run(svc_oa.ask("naqsh for itching", issue_id="2025-11"))
    assert res_oa["ai_enabled"] is True
    assert res_oa["provider"] == "openai"
    assert 'href="/editions/2025-11/051-' in res_oa["answer_html"]
    assert any("يَا حَافِظُ" in b["arabic"] for b in res_oa["verbatim_arabic"])


def test_chat_handles_upstream_error_gracefully_and_enforces_rate_limit(store, settings_no_key):
    from app.chat import ChatService, RateLimitExceeded

    def err_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "upstream down"})

    s = replace(settings_no_key, ai_provider="gemini", gemini_api_key="test-key", chat_rate_limit_per_min=1)
    client = httpx.AsyncClient(transport=httpx.MockTransport(err_handler))
    svc = ChatService(store, s, http_client=client)

    res = asyncio.run(svc.ask("stubborn winter cold", client_ip="10.0.0.1"))
    assert res["ai_enabled"] is False
    assert res["fallback_notice"] is not None
    assert len(res["citations"]) >= 1

    with pytest.raises(RateLimitExceeded):
        asyncio.run(svc.ask("cough", client_ip="10.0.0.1"))


def test_chat_bilingual_retrieval_finds_diabetes_and_cough_despite_generic_totka(store, settings_no_key):
    from app.chat import ChatService

    svc = ChatService(store, settings_no_key)
    res = asyncio.run(svc.ask("Please tell me any totka for sugar and khansi"))
    titles = " | ".join(c["title_en"].lower() for c in res["citations"])
    assert "diabetes" in titles or "sugar" in titles
    assert "cough" in titles or "asthma" in titles


def test_chat_uncited_no_match_llm_reply_attaches_no_unrelated_arabic_or_citations(store, settings_no_key):
    from app.chat import ChatService

    def no_match_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": "No matching entry was found in the currently loaded editions for that topic."
                                }
                            ]
                        }
                    }
                ]
            },
        )

    s = replace(settings_no_key, ai_provider="gemini", gemini_api_key="secret-gem-key")
    client = httpx.AsyncClient(transport=httpx.MockTransport(no_match_handler))
    svc = ChatService(store, s, http_client=client)
    res = asyncio.run(svc.ask("quantum physics cough"))
    assert res["ai_enabled"] is True
    assert res["citations"] == []
    assert res["verbatim_arabic"] == []
    assert res["has_medical_content"] is False


def test_chat_upstream_error_logs_warning_without_leaking_api_key(store, settings_no_key, caplog):
    import logging
    from app.chat import ChatService

    def err_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid api key"}, request=request)

    s = replace(settings_no_key, ai_provider="gemini", gemini_api_key="SUPER_SECRET_KEY_12345")
    client = httpx.AsyncClient(transport=httpx.MockTransport(err_handler))
    svc = ChatService(store, s, http_client=client)

    with caplog.at_level(logging.WARNING, logger="app.chat"):
        res = asyncio.run(svc.ask("stubborn winter cold"))
    assert res["ai_enabled"] is False
    assert any("gemini" in rec.message.lower() for rec in caplog.records)
    assert all("SUPER_SECRET_KEY_12345" not in rec.message for rec in caplog.records)

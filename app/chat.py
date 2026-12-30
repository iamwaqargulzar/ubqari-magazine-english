"""Grounded RAG Q&A service backed by SQLite FTS5 with verbatim Arabic guardrails."""

from __future__ import annotations

import logging
import re
import time
from collections import defaultdict, deque
from typing import Any

import httpx

from app.config import Settings
from app.db import KBStore, sanitize_fts_tokens
from app.formatting import render_chat_markdown

logger = logging.getLogger(__name__)

_GENERIC_INTENT_WORDS = {
    "totka", "nuskha", "remedy", "remedies", "wazifa", "wazaif", "amal",
    "dua", "duas", "treatment", "cure", "prescription", "tip", "tips",
    "herbal", "spiritual", "practice", "verified", "tested",
}

_STOPWORDS = {
    "a", "an", "and", "any", "are", "about", "as", "at", "be", "can", "could",
    "do", "does", "for", "from", "give", "have", "help", "how", "i", "in", "is",
    "it", "magazine", "me", "my", "of", "on", "or", "please", "read", "say",
    "share", "some", "tell", "that", "the", "there", "this", "to", "ubqari",
    "us", "was", "what", "when", "where", "which", "who", "with", "would", "you",
    "ka", "ke", "ki", "ko", "se", "mein", "hai", "hain", "kya", "koi", "liye",
    "bataein", "batayein", "batao", "bata", "aur", "par",
}

_SYNONYMS: dict[str, list[str]] = {
    "sugar": ["diabetes", "blood"],
    "diabetes": ["sugar", "kortumma"],
    "jadu": ["magic", "sorcery", "sihr"],
    "magic": ["sihr", "sorcery", "jadu"],
    "sorcery": ["magic", "sihr", "jadu"],
    "sihr": ["magic", "sorcery"],
    "rizq": ["sustenance", "wealth", "livelihood"],
    "wealth": ["rizq", "sustenance", "barakat"],
    "income": ["rizq", "livelihood", "sustenance"],
    "shadi": ["marriage", "nikah"],
    "marriage": ["shadi", "nikah"],
    "aulad": ["infertility", "childless", "children"],
    "baby": ["infertility", "childless", "children"],
    "childless": ["infertility", "children"],
    "khansi": ["cough", "asthma"],
    "cough": ["asthma", "joshanda"],
    "dama": ["asthma", "cough"],
    "nazar": ["evil", "protection"],
    "kharish": ["itching", "skin"],
    "itching": ["kharish", "skin", "rash"],
    "sardi": ["cold", "winter", "chills"],
    "cold": ["winter", "chills", "mustard"],
    "bukhar": ["fever"],
    "motapa": ["obesity", "belly"],
    "obesity": ["belly", "weight"],
    "totka": ["remedy", "herbal"],
    "nuskha": ["remedy", "prescription"],
    "amal": ["wazifa", "practice"],
    "taweez": ["naqsh", "amulet"],
    "naqsh": ["taweez", "amulet"],
    "khawab": ["dream", "dreams"],
    "dreams": ["dream", "interpretation"],
    "fear": ["dread", "protection", "peace"],
}

_CITE_ID_RE = re.compile(r"\[([a-zA-Z0-9_-]{4,40})\]")

_SYSTEM_PROMPT = """You are "Ask Ubqari", a gentle, trustworthy family knowledge assistant for the Ubqari Magazine Knowledge Base.

Strict rules:
1. Answer ONLY using the provided Ubqari Magazine excerpts below. Never invent remedies, wazaif, dosages, or counts not present in the excerpts.
2. If the provided excerpts do not answer the user's question, say honestly that no matching entry was found in the currently loaded editions, and invite them to try different keywords.
3. Cite every claim inline using the exact article ID in square brackets, like [nov2025_051] or [nov2025_011].
4. CRITICAL ARABIC RULE: NEVER write, copy, or re-type Arabic script in your response. The interface automatically displays verified verbatim Arabic cards with diacritics and transliteration from the database right below your answer. Simply refer readers to the verified Arabic card(s) below (e.g., "Recite the verified Arabic text shown below").
5. Keep your tone warm, clear, respectful, and concise—easy for elders and family members to read on a phone. Summarize steps, timings, and counts clearly with bullet points where helpful.
6. If any cited entry is an herbal or physical remedy, include one brief line reminding the reader to consult a qualified doctor alongside traditional home remedies.
"""


class RateLimitExceeded(Exception):
    """Raised when a client IP exceeds the configured per-minute chat rate limit."""


class RateLimiter:
    """In-memory sliding-window per-IP rate limiter."""

    def __init__(self, max_per_minute: int = 15):
        self.max_per_minute = max(1, int(max_per_minute))
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, client_ip: str, now: float | None = None) -> bool:
        ts = time.monotonic() if now is None else now
        bucket = self._hits[client_ip or "unknown"]
        cutoff = ts - 60.0
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_per_minute:
            return False
        bucket.append(ts)
        return True


def expand_query(question: str) -> str:
    """Remove English/Roman-Urdu stopwords and append domain synonyms for better FTS recall."""
    tokens = sanitize_fts_tokens(question)
    core: list[str] = []
    expanded: list[str] = []
    for tok in tokens:
        low = tok.lower()
        if low in _STOPWORDS:
            continue
        if tok not in core:
            core.append(tok)
        if tok not in expanded:
            expanded.append(tok)
        for syn in _SYNONYMS.get(low, []):
            if syn not in expanded:
                expanded.append(syn)
    if not expanded:
        return " ".join(tokens)
    return " ".join(expanded)


class ChatService:
    """Retrieves matching articles from SQLite FTS5 and generates grounded cited answers."""

    def __init__(
        self,
        store: KBStore,
        settings: Settings,
        http_client: httpx.AsyncClient | None = None,
    ):
        self.store = store
        self.settings = settings
        self._http_client = http_client
        self.rate_limiter = RateLimiter(settings.chat_rate_limit_per_min)

    def _retrieve_context(self, question: str, issue_id: str | None) -> list[dict[str, Any]]:
        tokens = [t for t in sanitize_fts_tokens(question) if t.lower() not in _STOPWORDS]
        if not tokens:
            return []

        specific = [t for t in tokens if t.lower() not in _GENERIC_INTENT_WORDS]
        concept_tokens = specific if specific else tokens

        # Build per-concept expanded search queries so multi-topic bilingual questions
        # (e.g. "totka for sugar and khansi") retrieve top hits for EVERY topic rather than
        # getting drowned out by a generic word like "totka".
        seen_ids: list[str] = []

        # 1. Try combined specific query first (catches articles matching all concepts together)
        if len(concept_tokens) >= 2:
            combined_res = self.store.search(" ".join(concept_tokens), issue_id=issue_id, limit=3)
            # Only keep combined results if they came from a real multi-term hit or single concept
            for it in combined_res["items"]:
                if it["id"] not in seen_ids:
                    seen_ids.append(it["id"])

        # 2. Query each concept with its bilingual synonyms (round-robin up to 6 total)
        per_concept_lists: list[list[str]] = []
        for tok in concept_tokens[:4]:
            syns = _SYNONYMS.get(tok.lower(), [])
            candidates: list[str] = []
            for term in [tok, *syns]:
                r = self.store.search(term, issue_id=issue_id, limit=4)
                for it in r["items"]:
                    if it["id"] not in candidates:
                        candidates.append(it["id"])
            if candidates:
                per_concept_lists.append(candidates)

        if per_concept_lists:
            # Prefer specific-concept matches first by interleaving across concepts
            interleaved: list[str] = []
            max_depth = max(len(lst) for lst in per_concept_lists)
            for idx in range(max_depth):
                for lst in per_concept_lists:
                    if idx < len(lst) and lst[idx] not in interleaved:
                        interleaved.append(lst[idx])
                    if len(interleaved) >= 6:
                        break
                if len(interleaved) >= 6:
                    break
            seen_ids = interleaved
        elif not seen_ids:
            res = self.store.search(expand_query(question), issue_id=issue_id, limit=6)
            seen_ids = [it["id"] for it in res["items"]]

        full_articles: list[dict[str, Any]] = []
        for aid in seen_ids[:6]:
            art = self.store.get_article_by_id(aid)
            if art:
                full_articles.append(art)
        return full_articles

    def _build_context_block(self, articles: list[dict[str, Any]]) -> str:
        parts = []
        for art in articles:
            month = art["issue"].get("month_label") if isinstance(art.get("issue"), dict) else art.get("issue", "")
            body_trimmed = (art.get("body_en") or "")[:1800]
            ar_summary = ""
            if art.get("arabic_blocks"):
                labels = [
                    f"- ({b['type']}) {b.get('reference') or b.get('transliteration') or 'Arabic block'}: {b.get('translation_en') or ''}"
                    for b in art["arabic_blocks"][:5]
                ]
                ar_summary = "\nVerified Arabic cards attached from DB:\n" + "\n".join(labels)
            diag_note = "\n[Includes original Naqsh/Diagram page scan]" if art.get("diagram_urls") else ""
            parts.append(
                f"=== [{art['id']}] {art['title_en']} ===\n"
                f"Edition: {month} | Mag Page: {art.get('mag_pages')} | Category: {art.get('category_label')}\n"
                f"Summary: {art.get('summary_en') or ''}\n"
                f"Content:\n{body_trimmed}{ar_summary}{diag_note}"
            )
        return "\n\n".join(parts)

    async def _call_gemini(self, prompt_text: str, history: list[dict[str, str]]) -> str:
        model = self.settings.ai_model or "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        contents = []
        for turn in history[-4:]:
            role = "model" if turn.get("role") == "assistant" else "user"
            text = str(turn.get("content") or "")[:600].strip()
            if text:
                contents.append({"role": role, "parts": [{"text": text}]})
        contents.append({"role": "user", "parts": [{"text": prompt_text}]})

        payload = {
            "system_instruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900},
        }
        client = self._http_client or httpx.AsyncClient(timeout=25.0)
        close_after = self._http_client is None
        try:
            resp = await client.post(
                url,
                params={"key": self.settings.gemini_api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates") or []
            parts = (candidates[0].get("content") or {}).get("parts") or []
            return "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
        finally:
            if close_after:
                await client.aclose()

    async def _call_openai(self, prompt_text: str, history: list[dict[str, str]]) -> str:
        model = self.settings.ai_model or "gpt-4o-mini"
        url = f"{self.settings.openai_base_url}/chat/completions"
        messages = [{"role": "system", "content": _SYSTEM_PROMPT}]
        for turn in history[-4:]:
            role = "assistant" if turn.get("role") == "assistant" else "user"
            text = str(turn.get("content") or "")[:600].strip()
            if text:
                messages.append({"role": role, "content": text})
        messages.append({"role": "user", "content": prompt_text})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 900,
        }
        client = self._http_client or httpx.AsyncClient(timeout=25.0)
        close_after = self._http_client is None
        try:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return (data["choices"][0]["message"]["content"] or "").strip()
        finally:
            if close_after:
                await client.aclose()

    def _package_response(
        self,
        answer_md: str,
        retrieved: list[dict[str, Any]],
        ai_enabled: bool,
        provider: str | None,
        fallback_notice: str | None = None,
    ) -> dict[str, Any]:
        by_id = {}
        for art in retrieved:
            month = art["issue"].get("month_label") if isinstance(art.get("issue"), dict) else art.get("issue", "")
            by_id[art["id"]] = {
                "id": art["id"],
                "issue_id": art["issue_id"],
                "month_label": month,
                "slug": art["slug"],
                "url": art["url"],
                "title_en": art["title_en"],
                "mag_pages": art["mag_pages"],
                "category": art["category"],
                "category_short": art["category_short"],
                "summary_en": art.get("summary_en") or "",
                "has_visual_diagram": bool(art.get("has_visual_diagram")),
                "diagram_urls": art.get("diagram_urls") or [],
            }

        cited_ids = []
        for cid in _CITE_ID_RE.findall(answer_md):
            if cid in by_id and cid not in cited_ids:
                cited_ids.append(cid)

        # Only fall back to top retrieved articles in direct search-fallback mode (ai_enabled=False).
        # When an LLM answered with zero [article_id] citations (e.g., "no matching entry found"),
        # do not attach unrelated citations or Arabic cards.
        if cited_ids:
            selected_ids = cited_ids
        elif not ai_enabled:
            selected_ids = [a["id"] for a in retrieved[:4]]
        else:
            selected_ids = []
        citations = [by_id[aid] for aid in selected_ids if aid in by_id]

        # Pull verbatim Arabic strictly from SQLite for cited/selected articles
        verbatim_arabic: list[dict[str, Any]] = []
        seen_ar: set[str] = set()
        selected_set = set(selected_ids)
        has_medical = False
        for art in retrieved:
            if art["id"] not in selected_set:
                continue
            if art.get("is_medical"):
                has_medical = True
            month = art["issue"].get("month_label") if isinstance(art.get("issue"), dict) else ""
            for ab in art.get("arabic_blocks") or []:
                norm = re.sub(r"\s+", " ", ab["arabic"]).strip()
                if norm in seen_ar:
                    continue
                seen_ar.add(norm)
                verbatim_arabic.append(
                    {
                        "type": ab.get("type") or "phrase",
                        "reference": ab.get("reference"),
                        "arabic": ab["arabic"],
                        "transliteration": ab.get("transliteration") or "",
                        "translation_en": ab.get("translation_en") or "",
                        "arabic_corrected": ab.get("arabic_corrected") or "",
                        "corrections": ab.get("corrections") or [],
                        "correction_source": ab.get("correction_source") or "",
                        "article_id": art["id"],
                        "article_title": art["title_en"],
                        "article_url": art["url"],
                        "edition": month,
                        "mag_pages": art["mag_pages"],
                    }
                )

        answer_html = render_chat_markdown(answer_md, by_id)
        return {
            "ai_enabled": ai_enabled,
            "provider": provider,
            "answer_md": answer_md,
            "answer_html": answer_html,
            "citations": citations,
            "verbatim_arabic": verbatim_arabic,
            "has_medical_content": has_medical,
            "fallback_notice": fallback_notice,
        }

    def _build_search_fallback_md(self, question: str, retrieved: list[dict[str, Any]]) -> str:
        if not retrieved:
            return (
                "No matching entries were found in the currently loaded Ubqari editions for that question. "
                "Try simpler keywords (English, Roman Urdu, or Arabic) or explore **Browse by Need**."
            )
        lines = [
            f"Here are the closest matching entries from the Ubqari Knowledge Base for **{question}**:",
            "",
        ]
        for art in retrieved[:4]:
            summary = art.get("summary_en") or (art.get("body_en") or "")[:180]
            lines.append(f"- **{art['title_en']}** [{art['id']}] — {summary}")
        return "\n".join(lines)

    async def ask(
        self,
        question: str,
        issue_id: str | None = None,
        history: list[dict[str, Any]] | None = None,
        client_ip: str = "127.0.0.1",
    ) -> dict[str, Any]:
        if not self.rate_limiter.allow(client_ip):
            raise RateLimitExceeded("Too many requests. Please wait a moment before asking another question.")

        clean_q = (question or "").strip()[:500]
        if not clean_q:
            return self._package_response(
                "Please enter a question about a remedy, wazifa, dua, or topic from Ubqari Magazine.",
                [],
                ai_enabled=bool(self.settings.active_ai_provider()),
                provider=self.settings.active_ai_provider(),
            )

        retrieved = self._retrieve_context(clean_q, issue_id)
        provider = self.settings.active_ai_provider()

        if not provider:
            fallback_md = self._build_search_fallback_md(clean_q, retrieved)
            return self._package_response(
                fallback_md,
                retrieved,
                ai_enabled=False,
                provider=None,
                fallback_notice=(
                    "Written answers are switched off on this site. "
                    "These are the closest articles and Arabic texts from the magazine."
                ),
            )

        if not retrieved:
            return self._package_response(
                "I could not find any matching entry in the currently loaded Ubqari Magazine editions for that query. "
                "Try searching with a shorter keyword, Roman Urdu term, or browsing by need.",
                [],
                ai_enabled=True,
                provider=provider,
            )

        context_block = self._build_context_block(retrieved)
        prompt_text = f"User Question: {clean_q}\n\nRetrieved Ubqari Magazine Excerpts:\n\n{context_block}"
        clean_history = history or []

        try:
            if provider == "gemini":
                answer_md = await self._call_gemini(prompt_text, clean_history)
            else:
                answer_md = await self._call_openai(prompt_text, clean_history)
            if not answer_md:
                raise ValueError("Empty LLM response")
            return self._package_response(answer_md, retrieved, ai_enabled=True, provider=provider)
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "LLM provider %s returned HTTP %s; falling back to search",
                provider,
                exc.response.status_code if exc.response is not None else "error",
            )
            fallback_md = self._build_search_fallback_md(clean_q, retrieved)
            return self._package_response(
                fallback_md,
                retrieved,
                ai_enabled=False,
                provider=provider,
                fallback_notice="The AI assistant is temporarily unavailable. Showing direct Knowledge Base matches below.",
            )
        except Exception as exc:
            logger.warning(
                "LLM provider %s failed (%s); falling back to search",
                provider,
                type(exc).__name__,
            )
            fallback_md = self._build_search_fallback_md(clean_q, retrieved)
            return self._package_response(
                fallback_md,
                retrieved,
                ai_enabled=False,
                provider=provider,
                fallback_notice="The AI assistant is temporarily unavailable. Showing direct Knowledge Base matches below.",
            )

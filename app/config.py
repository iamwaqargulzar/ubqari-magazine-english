"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    base_dir: Path
    db_path: Path
    issues_dir: Path
    port: int
    ai_provider: str
    gemini_api_key: str
    openai_api_key: str
    openai_base_url: str
    ai_model: str
    chat_rate_limit_per_min: int
    site_title: str
    site_url: str = ""  # public address; set only by scripts/build_static.py, turns on indexing and turns off Ask

    def active_ai_provider(self) -> str | None:
        pref = (self.ai_provider or "auto").strip().lower()
        if pref == "gemini":
            return "gemini" if self.gemini_api_key else None
        if pref == "openai":
            return "openai" if self.openai_api_key else None
        if pref == "none" or pref == "off":
            return None
        # auto
        if self.gemini_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        return None


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(1, int(raw))
    except ValueError:
        return default


def load_settings(base_dir: Path | None = None) -> Settings:
    root = Path(base_dir) if base_dir else REPO_ROOT
    db_override = os.getenv("KB_DB_PATH", "").strip()
    db_path = Path(db_override) if db_override else (root / "kb" / "ubqari_kb.sqlite")
    issues_override = os.getenv("KB_ISSUES_DIR", "").strip()
    issues_dir = Path(issues_override) if issues_override else (root / "issues")

    return Settings(
        base_dir=root,
        db_path=db_path,
        issues_dir=issues_dir,
        port=_env_int("PORT", 8000),
        ai_provider=os.getenv("AI_PROVIDER", "auto").strip() or "auto",
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        ai_model=os.getenv("AI_MODEL", "").strip(),
        chat_rate_limit_per_min=_env_int("CHAT_RATE_LIMIT_PER_MIN", 15),
        site_title=os.getenv("SITE_TITLE", "Ubqari Magazine Knowledge Base").strip() or "Ubqari Magazine Knowledge Base",
    )

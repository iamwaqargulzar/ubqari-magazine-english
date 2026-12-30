"""Shared Arabic / Urdu text normalization helpers for FTS5 indexing and search."""

import re

# Arabic harakat / tashkeel (U+064B..U+065F), superscript alef (U+0670),
# Quranic annotation marks (U+06D6..U+06ED), and tatweel (U+0640).
_ARABIC_DIACRITICS_RE = re.compile(r"[\u0640\u064B-\u065F\u0670\u06D6-\u06ED]")

_CHAR_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ی": "ي",
        "ے": "ي",
        "ة": "ه",
        "ہ": "ه",
        "ھ": "ه",
        "ک": "ك",
        "ؤ": "و",
        "ئ": "ي",
    }
)


def normalize_arabic(text: str) -> str:
    """Strip Arabic diacritics and fold common Arabic/Urdu letter variants."""
    if not text:
        return ""
    cleaned = _ARABIC_DIACRITICS_RE.sub("", text)
    cleaned = cleaned.translate(_CHAR_MAP)
    return re.sub(r"\s+", " ", cleaned).strip()

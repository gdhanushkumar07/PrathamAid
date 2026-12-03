from __future__ import annotations

import re
import unicodedata
from typing import Any

TRANSLITERATION_MAP = {
    "seene me dard": "seene mein dard",
    "sine me dard": "seene mein dard",
    "chhati me dard": "chhati mein dard",
    "saans": "sans",
    "pasina": "paseena",
    "nahin": "nahi",
    "bhukh": "bhookh",
    "bukhar": "fever",
    "chakkar": "dizziness",
    "jwaram": "fever",
}


def detect_script(text: str) -> dict[str, Any]:
    has_latin = bool(re.search(r"[A-Za-z]", text))
    has_devanagari = bool(re.search(r"[\u0900-\u097F]", text))
    has_telugu = bool(re.search(r"[\u0C00-\u0C7F]", text))

    scripts = []
    if has_latin:
        scripts.append("latin")
    if has_devanagari:
        scripts.append("devanagari")
    if has_telugu:
        scripts.append("telugu")

    if len(scripts) > 1:
        primary = "mixed"
    elif len(scripts) == 1:
        primary = scripts[0]
    else:
        primary = "other"

    return {
        "primary_script": primary,
        "scripts_detected": scripts,
        "is_code_mixed": len(scripts) > 1 or any(
            tok in text.lower() for tok in ("mein", "hai", "nahi", "noppi", "ledu", "dard", "paseena")
        ),
    }


def normalize_complaint(raw_text: str) -> tuple[str, dict[str, Any]]:
    nfc = unicodedata.normalize("NFC", raw_text or "")
    cleaned = re.sub(r"\s+", " ", nfc).strip()
    lowered = cleaned.casefold()

    for src, dst in TRANSLITERATION_MAP.items():
        lowered = lowered.replace(src, dst)

    lang_info = detect_script(cleaned)
    lang_info["normalized_length"] = len(lowered)
    return lowered, lang_info

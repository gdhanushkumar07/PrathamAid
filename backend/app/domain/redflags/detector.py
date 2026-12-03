from __future__ import annotations

import re
from typing import Any

from app.core.config import load_yaml, settings
from app.schemas.triage import RedFlagHitOut


def _is_negated(text: str, match_start: int, match_end: int, neg_cfg: dict[str, Any]) -> tuple[bool, bool]:
    """
    Returns (is_clearly_negated, is_ambiguous).
    Per FR-RF-06: ambiguous negation still fires the flag as a safe default.
    """
    window_before = text[max(0, match_start - 28) : match_start]
    window_after = text[match_end : min(len(text), match_end + 24)]

    ambiguous_markers = neg_cfg.get("ambiguous_markers", [])
    for marker in ambiguous_markers:
        if marker in window_before or marker in window_after:
            return False, True

    for prefix in neg_cfg.get("prefixes", []):
        if window_before.endswith(prefix) or f" {prefix.strip()} " in f" {window_before}":
            return True, False

    for suffix in neg_cfg.get("suffixes", []):
        if window_after.startswith(suffix) or suffix in window_after:
            return True, False

    return False, False


# Lightweight learned/paraphrase pattern layer supplementing exact lexicon
LEARNED_PATTERNS: list[tuple[str, str, float]] = [
    ("chest_pain", r"(tightness|heaviness|crushing|squeezing).{0,15}(chest|heart|sternum|left)", 0.86),
    ("breathlessness", r"(breath|air|oxygen|breathing).{0,15}(short|hard|struggl|unable|gasping|panting)", 0.84),
    ("stroke_signs", r"(slur|weak|numb|droop).{0,18}(face|arm|leg|side|speech|mouth)", 0.88),
    ("unconsciousness", r"(blacked out|passed out|not responding|unresponsive|fell unconscious)", 0.91),
    ("severe_bleeding", r"(bleeding|blood).{0,15}(nonstop|lot|heavy|profuse|pool|vomit)", 0.87),
    ("anaphylaxis", r"(swollen|swelling).{0,15}(throat|tongue|lips|face).{0,20}(breath|allerg|rash)", 0.85),
]


def detect_red_flags(normalized_text: str) -> tuple[list[RedFlagHitOut], list[str], str]:
    lexicon_cfg = load_yaml(settings.lexicon_path)
    neg_cfg = load_yaml(settings.negations_path)
    lexicon_version = str(lexicon_cfg.get("version", "1.0.0"))
    flags_def = lexicon_cfg.get("flags", [])

    hits_by_code: dict[str, RedFlagHitOut] = {}
    checked_not_present: list[str] = []

    for flag in flags_def:
        code = flag["code"]
        label = flag["label"]
        min_hint = flag.get("min_level_hint")
        dept_hint = flag.get("department_hint")
        lex_match: str | None = None

        for term in flag.get("terms", []):
            t_norm = term.casefold()
            idx = normalized_text.find(t_norm)
            if idx != -1:
                negated, ambiguous = _is_negated(normalized_text, idx, idx + len(t_norm), neg_cfg)
                if not negated or ambiguous:
                    lex_match = term
                    break

        learned_match: str | None = None
        learned_score: float | None = None
        for l_code, pattern, score in LEARNED_PATTERNS:
            if l_code == code:
                m = re.search(pattern, normalized_text)
                if m:
                    negated, ambiguous = _is_negated(normalized_text, m.start(), m.end(), neg_cfg)
                    if not negated or ambiguous:
                        learned_match = m.group(0)
                        learned_score = score
                        break

        if lex_match and learned_match:
            hits_by_code[code] = RedFlagHitOut(
                flag_code=code,
                label=label,
                origin="both",
                matched_text=lex_match,
                min_level_hint=min_hint,
                department_hint=dept_hint,
                score=learned_score,
            )
        elif lex_match:
            hits_by_code[code] = RedFlagHitOut(
                flag_code=code,
                label=label,
                origin="lexicon",
                matched_text=lex_match,
                min_level_hint=min_hint,
                department_hint=dept_hint,
                score=1.0,
            )
        elif learned_match:
            hits_by_code[code] = RedFlagHitOut(
                flag_code=code,
                label=label,
                origin="learned",
                matched_text=learned_match,
                min_level_hint=min_hint,
                department_hint=dept_hint,
                score=learned_score,
            )
        else:
            checked_not_present.append(label)

    return list(hits_by_code.values()), checked_not_present, lexicon_version

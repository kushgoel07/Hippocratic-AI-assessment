"""
Lightweight schema validators. Plain dicts in/out so we don't pull pydantic;
this codebase intentionally has minimal dependencies (openai + python-dotenv).
"""
from __future__ import annotations

from typing import Any


def normalize_brief(brief: dict) -> dict:
    """
    Make sure a story brief has every field downstream agents expect, and
    fill in safe defaults if anything is missing or malformed.
    """
    blend = brief.get("genre_blend") or []
    if not blend:
        blend = [{"genre": "adventure", "sub": "quest", "weight": 1.0}]
    blend = _normalize_weights(blend)

    tone_blend = brief.get("tone_blend") or [{"tone": "warm", "weight": 1.0}]
    tone_blend = _normalize_weights(tone_blend, key="tone")

    return {
        "genre_blend": blend,
        "tone_blend": tone_blend,
        "characters": brief.get("characters") or [],
        "setting_hints": brief.get("setting_hints") or [],
        "themes": brief.get("themes") or [],
        "explicit_constraints": brief.get("explicit_constraints") or [],
        "soft_age_lean": brief.get("soft_age_lean") or "7-9",
        "age_range": _normalize_age_range(brief.get("age_range")),
        "reading_level": brief.get("reading_level") or "auto",
        "length_target_words": int(brief.get("length_target_words") or 1400),
        "darkness_dial": _clamp_float(brief.get("darkness_dial"), 0.5),
        "humor_dial": _clamp_float(brief.get("humor_dial"), 0.4),
        "stakes_dial": _clamp_float(brief.get("stakes_dial"), 0.6),
        "safety_flags": brief.get("safety_flags") or [],
        "transformations_applied": brief.get("transformations_applied") or [],
    }


def _normalize_weights(items: list[dict], key: str = "genre") -> list[dict]:
    if not items:
        return items
    total = sum(float(it.get("weight", 0) or 0) for it in items)
    if total <= 0:
        # equal split fallback
        even = 1.0 / len(items)
        for it in items:
            it["weight"] = even
        return items
    for it in items:
        it["weight"] = round(float(it.get("weight", 0) or 0) / total, 3)
    return items


def _normalize_age_range(v: Any) -> dict:
    """Coerce to {'min': int, 'max': int} clamped to 5-10. Default whole band."""
    if isinstance(v, dict):
        lo, hi = v.get("min", 5), v.get("max", 10)
    elif isinstance(v, (list, tuple)) and len(v) >= 2:
        lo, hi = v[0], v[1]
    else:
        lo, hi = 5, 10
    try:
        lo = max(5, min(10, int(lo)))
        hi = max(5, min(10, int(hi)))
    except (TypeError, ValueError):
        lo, hi = 5, 10
    if lo > hi:
        lo, hi = hi, lo
    return {"min": lo, "max": hi}


def _clamp_float(v: Any, default: float) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, f))


def normalize_variation(v: dict) -> dict:
    return {
        "structural_archetype": v.get("structural_archetype") or "hero-journey-mini",
        "narrative_spices": v.get("narrative_spices") or [],
        "voice": v.get("voice") or "folksy-warm",
        "anti_cliches": v.get("anti_cliches") or [],
        "rationale": v.get("rationale") or "",
    }


def normalize_story(s: dict) -> dict:
    return {
        "title": (s.get("title") or "Untitled").strip(),
        "body": (s.get("body") or "").strip(),
        "refrain_or_motif": s.get("refrain_or_motif") or "",
        "read_aloud_notes": s.get("read_aloud_notes") or "",
        "craft_moves_used": s.get("craft_moves_used") or [],
        "conflict_engine": s.get("conflict_engine") or {},
    }

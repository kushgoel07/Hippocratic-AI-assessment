"""
Variation engine.

One small LLM call that picks a coherent combination of:
  - structural archetype
  - 1-2 narrative spices
  - voice / register
  - 3-5 anti-cliches to avoid this time

It's a separate call (not random local sampling) so the choices are
*coherent* with the brief instead of awkward random combos. This is what
prevents two identical requests from producing structurally identical
stories.
"""
from __future__ import annotations

import json

from data.archetypes import (
    ANTI_CLICHES,
    ARCHETYPES,
    GENERIC_ANTI_CLICHES,
    NARRATIVE_SPICES,
    VOICES,
)
from llm_client import call_json
from schemas import normalize_variation

_SYSTEM = """You are the Variation Engine for a children's story system.

Two stories from the same brief should feel structurally different. Your
job is to pick a coherent combination of:

ARCHETYPES (pick exactly ONE):
{archetypes}

NARRATIVE SPICES (pick 1 or 2 that fit the brief well):
{spices}

VOICES (pick exactly ONE):
{voices}

ANTI-CLICHES (pick 3-5 to forbid this time, drawn from the bank below):
{anticliches}

Coherence rules:
- Length matters: if length_target_words < 450, prefer compact archetypes
  like in-medias-res, vignettes, day-in-the-life, riddle-structure. Avoid
  cumulative-tale and three-trials at very short lengths.
- Bedtime-calm + breathless-adventurer voice = bad fit. Don't do that.
- Second-person voice works best with day-in-the-life, in-medias-res, or
  riddle-structure.
- If the brief asks for a twist, twist-ending or slow-reveal fit; but don't
  pick twist-ending if length is very short.
- Prefer fresh combinations over the most obvious ones.

Return ONLY a JSON object:
{{
  "structural_archetype": "<one key from ARCHETYPES>",
  "narrative_spices": ["<key>", "<key (optional)>"],
  "voice": "<one key from VOICES>",
  "anti_cliches": ["<phrase>", ...],
  "rationale": "<one sentence explaining why these fit the brief>"
}}
"""


_SYSTEM_CACHE: str | None = None


def _build_system() -> str:
    global _SYSTEM_CACHE
    if _SYSTEM_CACHE is None:
        _SYSTEM_CACHE = _SYSTEM.format(
            archetypes="\n".join(f"- {k}: {v}" for k, v in ARCHETYPES.items()),
            spices="\n".join(f"- {k}: {v}" for k, v in NARRATIVE_SPICES.items()),
            voices="\n".join(f"- {k}: {v}" for k, v in VOICES.items()),
            anticliches=_render_anti_cliches(),
        )
    return _SYSTEM_CACHE


def _render_anti_cliches() -> str:
    lines = []
    for genre, bank in ANTI_CLICHES.items():
        lines.append(f"  [{genre}] " + " | ".join(bank))
    lines.append("  [generic] " + " | ".join(GENERIC_ANTI_CLICHES))
    return "\n".join(lines)


def pick_variation(brief: dict) -> dict:
    prompt = (
        "Brief:\n"
        f"{json.dumps({k: v for k, v in brief.items() if not k.startswith('_')}, indent=2)}\n\n"
        "Pick a coherent variation that will produce a fresh, structurally "
        "interesting story for this brief."
    )
    parsed = call_json(
        prompt,
        system=_build_system(),
        max_tokens=600,
        temperature=0.9,  # higher temp -> more variation across runs
        n=1,
    )[0]
    return normalize_variation(parsed)


if __name__ == "__main__":
    sample_brief = {
        "genre_blend": [
            {"genre": "adventure", "sub": "exploration-jungle", "weight": 0.6},
            {"genre": "friendship", "sub": "unlikely-pair", "weight": 0.4},
        ],
        "tone_blend": [{"tone": "warm", "weight": 1.0}],
        "soft_age_lean": "7-8",
        "length_target_words": 600,
        "darkness_dial": 0.5,
        "humor_dial": 0.4,
        "stakes_dial": 0.6,
    }
    print(json.dumps(pick_variation(sample_brief), indent=2))

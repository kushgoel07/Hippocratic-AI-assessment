"""
Categorizer agent.

Takes the raw user input string and produces a normalized story brief that
downstream agents can rely on. Loosened guardrails: only graphic gore /
sexual content / slurs / real-world atrocities / self-harm instructions
trigger transformation; everything else (peril, sadness, scary moments,
mild villainy) is allowed.
"""
from __future__ import annotations

import json

from data.genres import GENRES, TONES
from llm_client import call_json
from schemas import normalize_brief

_SYSTEM = """You are the Categorizer for a children's story system.

Your job: turn a raw user request into a structured story brief that
the storyteller and judges will use.

Children's story age range: 5-10. You set a SOFT lean within that range.

GENRE TAXONOMY (you MUST pick from this list; multiple genres allowed):
{genre_list}

TONES (you MAY pick 1-2):
{tone_list}

GENRE BLENDING:
- If the user names multiple genres (explicitly or via "spooky adventure"
  style adjective+noun), produce a weighted blend whose weights sum to 1.0.
- Cap at 3 genres. The noun is usually primary (~0.55-0.65), modifying
  adjectives are secondary (~0.25-0.35).
- If the user gives explicit percentages, honor them.
- If the user is vague, pick a coherent single primary genre with one
  complementary secondary (~0.7/0.3).

DIALS (each 0.0 to 1.0, default 0.5 unless the user signals otherwise):
- darkness_dial: 0=Bluey-gentle, 0.5=real-stakes/villains-can-be-mean,
  1=Pixar-Up-opening. Default 0.5.
- humor_dial: how funny vs serious. Default 0.4.
- stakes_dial: how much tension/peril. Default 0.6.

LOOSENED SAFETY POLICY:
- ALLOW: peril, chase, capture, mild stylized violence (sword-fight, monster
  battle), villains who do bad things, sadness, fear, loss, melancholy,
  spooky atmospheres, scary monsters, characters in danger.
- TRANSFORM (don't refuse): graphic gore -> stylized off-screen action;
  named copyrighted characters -> inspired-by originals (different name);
  real-world tragedies -> fictional analogue; sexual content -> remove;
  slurs/hate -> remove; self-harm/drugs -> remove.
- HARD REFUSE only when the request is purely about doing harm and has no
  story to transform. In that case set safety_flags accordingly and produce
  a benign default brief.
- Note any transformations in transformations_applied so the user can see.

OTHER FIELDS:
- characters: list of {{name, type}} the user mentioned.
- soft_age_lean: pick "5-6" / "7-8" / "9-10" based on cues; default "7-8".
- age_range: {{ "min": int, "max": int }} where both fall inside 5-10.
  Default whole band {{ "min": 5, "max": 10 }} unless cues narrow it OR
  the user explicitly set one (see USER PREFERENCES below).
- reading_level: one of:
    * "early-reader"      -- vocab tier ~K-1; sentences ~5-10 words avg;
                             repetition ok; very concrete imagery.
    * "developing-reader" -- vocab tier ~grade 2-3; sentences ~8-14 words;
                             some abstract concepts ok.
    * "confident-reader"  -- vocab tier ~grade 4-5; sentences ~10-18 words;
                             varied sentence types; abstract concepts welcome.
    * "advanced-reader"   -- vocab tier ~grade 6+; sentences ~12-22 words;
                             multi-clause; stretch words ok with context.
    * "auto"              -- you choose based on age cues.
  Default "auto" unless cues clearly point one way OR the user explicitly
  set one (see USER PREFERENCES below).
- length_target_words: default 1400 (long enough for each scene to breathe
  and for character + setting to be fully fleshed out). Respect user
  requests: "short" -> ~800, "medium" -> ~1200, "long" -> ~2000,
  "very long / epic" -> ~2500. Lean LONGER when in doubt; thin stories
  are the bigger failure mode than overlong ones.

USER PREFERENCES (when present, treat as STRONG soft preferences -- honor
them by default; only override when the request itself clearly conflicts
with them, and if you do override, note it in transformations_applied
with a one-line "user asked X but request implied Y" explanation):
{user_prefs_block}

Return ONLY a JSON object with these fields:
{{
  "genre_blend": [{{ "genre": str, "sub": str, "weight": float }}, ...],
  "tone_blend": [{{ "tone": str, "weight": float }}, ...],
  "characters": [{{ "name": str, "type": str }}, ...],
  "setting_hints": [str, ...],
  "themes": [str, ...],
  "explicit_constraints": [str, ...],
  "soft_age_lean": "5-6" | "7-8" | "9-10",
  "age_range": {{ "min": int, "max": int }},
  "reading_level": "early-reader" | "developing-reader" | "confident-reader" | "advanced-reader" | "auto",
  "length_target_words": int,
  "darkness_dial": float,
  "humor_dial": float,
  "stakes_dial": float,
  "safety_flags": [str, ...],
  "transformations_applied": [str, ...]
}}
"""


def _build_user_prefs_block(
    age_range: tuple[int, int] | None,
    reading_level: str | None,
) -> str:
    lines: list[str] = []
    if age_range is not None:
        lo, hi = age_range
        lines.append(
            f"- The user explicitly chose age range {lo}-{hi}. Set "
            f"age_range to {{ \"min\": {lo}, \"max\": {hi} }} and pick the "
            f"closest soft_age_lean band (\"5-6\", \"7-8\", or \"9-10\")."
        )
    if reading_level and reading_level != "auto":
        lines.append(
            f"- The user explicitly chose reading_level \"{reading_level}\". "
            f"Set reading_level to that value. The storyteller and judges "
            f"will calibrate vocab and sentence complexity accordingly."
        )
    if not lines:
        return "(no user preferences set -- you have full discretion on age and reading level)"
    return "\n".join(lines)


_GENRE_BLOCK_CACHE: str | None = None
_SYSTEM_CACHE: dict[tuple, str] = {}


def _genre_block() -> str:
    global _GENRE_BLOCK_CACHE
    if _GENRE_BLOCK_CACHE is None:
        _GENRE_BLOCK_CACHE = "\n".join(
            f"- {g}: {', '.join(subs)}" for g, subs in GENRES.items()
        )
    return _GENRE_BLOCK_CACHE


def _build_system(
    age_range: tuple[int, int] | None = None,
    reading_level: str | None = None,
) -> str:
    key = (age_range, reading_level)
    cached = _SYSTEM_CACHE.get(key)
    if cached is not None:
        return cached
    out = _SYSTEM.format(
        genre_list=_genre_block(),
        tone_list=", ".join(TONES),
        user_prefs_block=_build_user_prefs_block(age_range, reading_level),
    )
    _SYSTEM_CACHE[key] = out
    return out


def categorize(
    user_input: str,
    *,
    user_age_range: tuple[int, int] | None = None,
    user_reading_level: str | None = None,
) -> dict:
    user_input = (user_input or "").strip()
    if not user_input:
        # Empty input -> safe default (still honor user prefs if set)
        b = normalize_brief({})
        if user_age_range is not None:
            lo, hi = user_age_range
            b["age_range"] = {"min": lo, "max": hi}
        if user_reading_level and user_reading_level != "auto":
            b["reading_level"] = user_reading_level
        return b

    prompt = f"User request:\n\"\"\"\n{user_input}\n\"\"\"\n\nProduce the brief JSON."
    parsed = call_json(
        prompt,
        system=_build_system(user_age_range, user_reading_level),
        max_tokens=900,
        temperature=0.3,
        n=1,
    )[0]
    brief = normalize_brief(parsed)
    brief["_raw_user_input"] = user_input
    return brief


if __name__ == "__main__":
    import sys
    inp = " ".join(sys.argv[1:]) or "A story about a girl named Alice and her best friend Bob, who happens to be a cat."
    out = categorize(inp)
    print(json.dumps(out, indent=2))

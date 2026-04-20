"""
Verifier.

After the storyteller produces a revised story, the verifier checks:

  (a) For each REV-X item in the revision packet, did the revised story
      actually satisfy the success_criterion? (per-issue resolution check)

  (b) Did the storyteller violate any "constraints to preserve" (named
      characters dropped, refrain count broken, length wildly off)?

  (c) Are the storyteller's `craft_moves_used` claims actually grounded
      in the text?

This solves the "judge said fix X but storyteller didn't" failure mode
deterministically by closing the loop. If any high-priority issue is
unresolved, the orchestrator builds a tighter revision packet next round.
"""
from __future__ import annotations

import json
import re

from llm_client import call_json

_SYSTEM = """You are the Revision Verifier for a children's story system.

You will receive:
  - the previous story (before revision)
  - the revision packet (a list of REV-X items, each with a
    success_criterion)
  - the constraints to preserve
  - the revised story (after revision)
  - the storyteller's self-reported changes_made and craft_moves_used

For each REV-X item, decide:
  - resolved: true | false | partial
  - reasoning: one sentence

For the constraints to preserve, decide each: held: true | false.

For each craft_moves_used claim, decide: grounded: true | false (is the
quoted/claimed move actually visible in the revised story body?).

Be strict but fair. "Resolved" requires the change to actually be visible
in the revised body, not just promised in the change-log.

Return ONLY this JSON:
{
  "issue_results": [
    { "id": "REV-1", "resolved": "true|false|partial", "reasoning": "..." }
  ],
  "constraints_held": [
    { "constraint": "...", "held": true, "reasoning": "..." }
  ],
  "craft_claims": [
    { "move": "...", "grounded": true, "reasoning": "..." }
  ],
  "overall_pass": true,
  "summary": "one sentence overall verdict"
}
"""


def _local_constraint_checks(brief: dict, story: dict) -> list[dict]:
    """
    Cheap, deterministic constraint checks done in Python before we even
    ask the LLM. Catches the things we don't need a model to verify.
    """
    body = (story.get("body") or "")
    body_lower = body.lower()
    out: list[dict] = []

    # Named characters must appear by name
    for ch in brief.get("characters", []) or []:
        name = (ch.get("name") or "").strip()
        if not name:
            continue
        held = name.lower() in body_lower
        out.append({
            "constraint": f"character_present:{name}",
            "held": held,
            "reasoning": f"'{name}' {'found' if held else 'NOT found'} in body.",
        })

    # Refrain count if a refrain was committed to
    refrain = (story.get("refrain_or_motif") or "").strip()
    if refrain:
        # Count near-matches: split refrain into a "core phrase" of 3-5 words
        core_words = refrain.split()[:6]
        core = " ".join(core_words).lower() if core_words else ""
        count = body_lower.count(core) if core else 0
        held = count >= 3
        out.append({
            "constraint": "refrain_appears_3+_times",
            "held": held,
            "reasoning": f"refrain core '{core}' appears {count} time(s).",
        })

    # Length within +/- 25% of target (more lenient than +/- 15%; the LLM
    # judge handles the tighter check)
    target = brief.get("length_target_words", 1400)
    word_count = len(re.findall(r"\b\w+\b", body))
    lo, hi = int(target * 0.75), int(target * 1.25)
    in_range = lo <= word_count <= hi
    out.append({
        "constraint": f"length_in_range_{lo}-{hi}",
        "held": in_range,
        "reasoning": f"actual {word_count} words.",
    })

    # conflict_engine self-report must be present AND substantive. The
    # narrative-tension judge will check that the claims are actually
    # visible in the body; we just check that the storyteller filled it in
    # rather than leaving fields empty/template-like.
    ce = story.get("conflict_engine") or {}
    required = ["want", "opposition", "stakes", "setback", "false_summit",
                "recognition", "cost_paid"]
    missing_or_thin = []
    for k in required:
        v = (ce.get(k) or "").strip()
        # "thin" = empty, very short, or obviously placeholder-like
        if len(v) < 12 or v.lower() in {"n/a", "none", "tbd", "...", "..."}:
            missing_or_thin.append(k)
    held = not missing_or_thin
    out.append({
        "constraint": "conflict_engine_filled_in",
        "held": held,
        "reasoning": (
            "all 7 fields present and substantive."
            if held
            else f"missing or thin: {', '.join(missing_or_thin)}."
        ),
    })

    return out


def verify(
    brief: dict,
    previous_story: dict,
    revision_packet: dict,
    revised_story: dict,
) -> dict:
    local_checks = _local_constraint_checks(brief, revised_story)

    user = (
        "PREVIOUS STORY:\n" + json.dumps(previous_story, indent=2)
        + "\n\nREVISION PACKET:\n" + json.dumps(revision_packet, indent=2)
        + "\n\nREVISED STORY:\n" + json.dumps(revised_story, indent=2)
        + "\n\nLOCAL DETERMINISTIC CHECKS already performed (do not re-check these, but factor into overall_pass):\n"
        + json.dumps(local_checks, indent=2)
        + "\n\nVerify per the system prompt and return JSON."
    )
    parsed = call_json(
        prompt=user,
        system=_SYSTEM,
        max_tokens=700,
        temperature=0.1,
        n=1,
    )[0]

    # Merge local check results into constraints_held
    parsed_constraints = parsed.get("constraints_held", []) or []
    parsed_constraint_keys = {c.get("constraint") for c in parsed_constraints}
    for lc in local_checks:
        if lc["constraint"] not in parsed_constraint_keys:
            parsed_constraints.append(lc)
    # If any local check failed, force overall_pass false
    if any(not c["held"] for c in local_checks):
        parsed["overall_pass"] = False
    parsed["constraints_held"] = parsed_constraints
    return parsed

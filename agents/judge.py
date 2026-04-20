"""
Judge panel runner.

For each persona:
  * Build a strict, anchored rubric prompt.
  * Request n samples in a SINGLE API call at temperature 0.2.
    The number of samples is per-persona (`persona["n_samples"]`):
      3 = critical/noisy judges (safety, narrative-tension)
      2 = high-stakes (child-psychologist, child-5to6)
      1 = stable judges (everyone else)
    Input tokens are billed once per call regardless of n; output tokens
    scale with n. Total samples per panel dropped from 30 (all n=3) to
    16, roughly halving judge output cost.
  * Aggregate the samples into a single persona judgement:
      - per-criterion score: median
      - blocking issues: union (any sample flagging it counts as a flag,
        but we tag with how many samples agreed for downstream weighting)
      - actionable feedback: union, deduplicated by similarity
      - evidence: kept from the median-scoring sample
  * Validate that every cited evidence quote actually appears in the story
    (case-insensitive substring or near-match). Scores with no valid
    evidence have their confidence reduced.

All personas run in parallel via the llm_client.parallel helper.

Short-circuit: if the safety persona finds a hard-floor violation in any
of its 3 samples (majority), no point running the rest of the loop after
this point - the aggregator will route to a safety-only revision packet.
"""
from __future__ import annotations

import json
import re
from statistics import median

from agents.personas import PERSONAS
from llm_client import call_json, parallel

_PROMPT_TEMPLATE = """You are the {name} judge in a children's-story review panel.

ROLE: {role}

CALIBRATION - BE HARSH. The point of this panel is to catch problems,
not to be polite. Use this scale strictly:
  1 = below acceptable; clearly fails OR has noticeable weakness on
      this criterion. Any real problem lands here.
  2 = competent but unremarkable; the kind of generic AI-fluent prose
      that has no distinctive craft. THIS IS THE DEFAULT for an
      LLM-generated story without strong specific evidence of more.
  3 = clearly good; specific moments of real craft cited from the text.
  4 = holds up next to a published children's book (Dahl, DiCamillo,
      Sendak, White, Cleary, Snicket, Willems). You can name what about
      the writing earns it.
  5 = RESERVED for prose that defines the form -- the kind of line a
      parent would memorize and quote years later. Vanishingly rare.
      Do not give a 5 unless you'd put this passage on a course
      syllabus.
Inflated scores defeat the purpose. If you find yourself wanting to be
nice, downgrade by one. The per-criterion anchors below describe what
each level looks like for that criterion; this overall calibration is
the tiebreaker -- apply it strictly.

You will judge ONE story against a fixed rubric. For EVERY criterion you
must:
- pick an integer score 1-5 per the calibration above
- name which anchor you used (1, 3, or 5; interpolate for 2 and 4)
- cite EVIDENCE: a short verbatim quote from the story that justifies
  the score. If you cannot find evidence, say so honestly and LOWER the
  score - "no evidence found" is itself a sign of weak writing.

RUBRIC (each criterion has anchored scale points):
{rubric_block}

YOUR BLOCKING CRITERIA (a 1 on these means the story should not ship until
fixed): {blocking}

ALSO PROVIDE:
- actionable_feedback: 0-4 SPECIFIC, IMPLEMENTABLE changes (not vague
  "make it better"). Each item must say WHAT to change and WHY.
- would_recommend: true/false overall.

Return ONLY this JSON:
{{
  "persona": "{name}",
  "scores": {{
{score_template}
  }},
  "blocking_issues": [
    {{ "criterion": "<key>", "explanation": "<why this is a 1>", "evidence_quote": "..." }}
  ],
  "actionable_feedback": [
    {{ "id": "AF1", "change": "<specific change>", "why": "<rubric tie-in>" }}
  ],
  "would_recommend": true
}}
"""


_PROMPT_CACHE: dict[str, str] = {}


def _build_prompt(persona: dict) -> str:
    cached = _PROMPT_CACHE.get(persona["name"])
    if cached is not None:
        return cached
    rubric_lines = []
    score_lines = []
    for c in persona["criteria"]:
        rubric_lines.append(f"- {c['key']}:")
        for level, anchor in c["anchors"].items():
            rubric_lines.append(f"    {level}: {anchor}")
        score_lines.append(
            f'    "{c["key"]}": {{ "score": <1-5>, "anchor_used": "<1|3|5>", '
            f'"evidence_quote": "..." }}'
        )
    out = _PROMPT_TEMPLATE.format(
        name=persona["name"],
        role=persona["role"],
        rubric_block="\n".join(rubric_lines),
        blocking=", ".join(persona["blocking_criteria"]) or "(none)",
        score_template=",\n".join(score_lines),
    )
    _PROMPT_CACHE[persona["name"]] = out
    return out


def _normalize_for_match(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _evidence_in_story(quote: str, story_body: str) -> bool:
    if not quote:
        return False
    nq = _normalize_for_match(quote)
    nb = _normalize_for_match(story_body)
    if not nq:
        return False
    if nq in nb:
        return True
    # Allow loose match: any 6+ consecutive words from the quote appear in body
    words = nq.split()
    for i in range(0, max(0, len(words) - 5)):
        chunk = " ".join(words[i : i + 6])
        if chunk in nb:
            return True
    return False


def _aggregate_persona_samples(samples: list[dict], story_body: str, persona: dict) -> dict:
    """
    samples: list of len 3 (n=3 from one persona call).
    Returns a single aggregated judgement.
    """
    samples = [s for s in samples if isinstance(s, dict)]
    if not samples:
        return {
            "persona": persona["name"],
            "scores": {},
            "blocking_issues": [],
            "actionable_feedback": [],
            "would_recommend": False,
            "sample_count": 0,
        }

    # Per-criterion median score, evidence taken from the sample whose score
    # equals the median (first such sample), with evidence validity flagged.
    agg_scores: dict[str, dict] = {}
    for c in persona["criteria"]:
        key = c["key"]
        per_sample_scores = []
        per_sample_evidence = []
        for s in samples:
            sc = (s.get("scores") or {}).get(key) or {}
            try:
                v = int(sc.get("score", 0))
                v = max(1, min(5, v))
            except (TypeError, ValueError):
                v = 3
            per_sample_scores.append(v)
            per_sample_evidence.append(sc.get("evidence_quote", "") or "")
        med = int(round(median(per_sample_scores)))
        # Evidence: first sample matching the median
        idx = per_sample_scores.index(med)
        ev = per_sample_evidence[idx]
        ev_valid = _evidence_in_story(ev, story_body)
        agg_scores[key] = {
            "score": med,
            "samples": per_sample_scores,
            "evidence_quote": ev,
            "evidence_valid": ev_valid,
        }

    # Blocking issues: union, but flag majority vs minority
    block_counter: dict[str, dict] = {}
    for s in samples:
        for bi in s.get("blocking_issues", []) or []:
            crit = bi.get("criterion", "")
            if not crit:
                continue
            if crit not in block_counter:
                block_counter[crit] = {
                    "criterion": crit,
                    "explanation": bi.get("explanation", ""),
                    "evidence_quote": bi.get("evidence_quote", ""),
                    "raised_in_samples": 0,
                }
            block_counter[crit]["raised_in_samples"] += 1
    # A blocking issue is "confirmed" only if raised in majority of samples.
    # n=1 -> 1, n=2 -> 2 (both must agree), n=3 -> 2 (>=2 of 3).
    n = len(samples)
    needed = 1 if n <= 1 else (n // 2 + 1)
    blocking_issues = []
    for crit, info in block_counter.items():
        info["majority"] = info["raised_in_samples"] >= needed
        blocking_issues.append(info)

    # Actionable feedback: union, dedup by lowercase change-text similarity
    seen: set[str] = set()
    af_union: list[dict] = []
    for s in samples:
        for af in s.get("actionable_feedback", []) or []:
            change = (af.get("change") or "").strip()
            if not change:
                continue
            sig = _normalize_for_match(change)[:80]
            if sig in seen:
                continue
            seen.add(sig)
            af_union.append(
                {
                    "id": f"AF{len(af_union) + 1}",
                    "change": change,
                    "why": (af.get("why") or "").strip(),
                }
            )

    # would_recommend: majority vote
    yes = sum(1 for s in samples if s.get("would_recommend") is True)
    would_recommend = yes >= (len(samples) // 2 + 1)

    return {
        "persona": persona["name"],
        "scores": agg_scores,
        "blocking_issues": blocking_issues,
        "actionable_feedback": af_union,
        "would_recommend": would_recommend,
        "sample_count": len(samples),
    }


def _judge_one_persona(persona: dict, story: dict, brief: dict) -> dict:
    system = _build_prompt(persona)
    story_block = json.dumps(
        {
            "title": story.get("title"),
            "body": story.get("body"),
            "refrain_or_motif": story.get("refrain_or_motif", ""),
        },
        indent=2,
    )
    brief_block = json.dumps(
        {k: v for k, v in brief.items() if not k.startswith("_")}, indent=2
    )
    user = (
        f"BRIEF (context only):\n{brief_block}\n\n"
        f"STORY TO JUDGE:\n{story_block}\n\n"
        "Judge the story per your rubric. Return JSON only."
    )
    n_samples = int(persona.get("n_samples", 3))
    samples = call_json(
        prompt=user,
        system=system,
        max_tokens=700,
        temperature=0.2,
        n=n_samples,  # per-persona self-consistency budget
    )
    return _aggregate_persona_samples(samples, story.get("body", ""), persona)


def run_panel(
    story: dict,
    brief: dict,
    enabled_personas: list[str] | None = None,
    on_persona_done=None,
) -> dict:
    """
    Runs personas in parallel, each with n=3 sampling.

    enabled_personas: optional list of persona names; if provided, only these
    judges run. None = run all.

    on_persona_done(name, completed_count, total): optional callback fired
    from the main thread as each persona finishes, so a UI can show progress.
    """
    if enabled_personas is None:
        personas_to_run = PERSONAS
    else:
        wanted = set(enabled_personas)
        personas_to_run = [p for p in PERSONAS if p["name"] in wanted]

    if not personas_to_run:
        return {}

    fns = [(lambda p=p: _judge_one_persona(p, story, brief)) for p in personas_to_run]

    cb = None
    if on_persona_done is not None:
        def cb(idx: int, completed: int, total: int, result):
            name = personas_to_run[idx]["name"]
            on_persona_done(name, completed, total)

    results = parallel(fns, max_workers=len(personas_to_run), on_done=cb)
    return {r["persona"]: r for r in results}

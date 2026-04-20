"""
Aggregator + revision packet builder.

Takes the panel results (one entry per persona, already self-consistent
via n=3 median) and decides:

  - safety veto?  -> hard-revise-just-safety
  - weighted score >= threshold AND no criterion-floor failures?  -> ACCEPT
  - else                                                          -> REVISE

When revising, it builds a prioritized revision packet keyed by REV-X
items, each with: issue, evidence_quote, required_change,
success_criterion. The revision packet is what closes the loop with the
verifier.

Priority order (safety first, then age-fit, then values, then craft, then
delight):
  1. safety-content blocking issues
  2. parent-caregiver blocking issues
  3. child-psychologist blocking issues
  4. age-fit (child-5to6 / child-9to10 floor)
  5. literacy / editor / marketing low scores
  6. diversity-representation issues

Conflict resolution: if a revision would worsen another criterion (the
verifier and judge will catch this on the next pass), we don't try to
prevent it preemptively - we let the loop resolve it. But we do trim the
packet to <=5 items so the storyteller isn't overwhelmed.
"""
from __future__ import annotations

from agents.personas import PERSONAS, get_persona

ACCEPT_THRESHOLD = 3.2     # weighted /5 (shifted down with calibration:
                           # the judge scale moved down 1, so 2 is now the
                           # AI-default. A weighted score >= 3.2 means the
                           # panel saw genuine craft in most criteria.)
CRITERION_FLOOR = 3        # any persona criterion below this is a "fix me"
                           # (2 is the AI-default score; a 3 means the judge
                           # saw clearly good craft on that criterion)
MAX_PACKET_ITEMS = 5
MAX_ITERATIONS = 3


def _persona_weighted_score(panel_result: dict, persona: dict) -> float:
    scores = panel_result["scores"]
    if not scores:
        return 0.0
    return sum(s["score"] for s in scores.values()) / len(scores)


def overall_score(panel: dict) -> float:
    """Weighted across personas using each persona's aggregation_weight."""
    total_w = 0.0
    weighted = 0.0
    for p in PERSONAS:
        result = panel.get(p["name"])
        if not result:
            continue
        ps = _persona_weighted_score(result, p)
        weighted += ps * p["aggregation_weight"]
        total_w += p["aggregation_weight"]
    return round(weighted / total_w, 3) if total_w else 0.0


def _safety_veto(panel: dict) -> list[dict]:
    """Return safety-blocking issues that fired in majority (>=2 of 3 samples)."""
    safety = panel.get("safety-content")
    if not safety:
        return []
    return [b for b in safety.get("blocking_issues", []) if b.get("majority")]


def _persona_priority(name: str) -> int:
    order = [
        "safety-content",
        "parent-caregiver",
        "child-psychologist",
        "narrative-tension",        # boring/linear stories are a critical failure
        "child-5to6",
        "child-9to10",
        "literacy-specialist",
        "childrens-book-editor",
        "marketing-child-delight",
        "diversity-representation",
    ]
    return order.index(name) if name in order else 99


def decide(panel: dict, iteration: int) -> dict:
    """
    Returns a decision dict:
      {
        "verdict": "accept" | "revise" | "abort",
        "overall_score": float,
        "reason": "...",
        "revision_packet": <packet> | None
      }
    """
    score = overall_score(panel)

    safety_blocks = _safety_veto(panel)
    if safety_blocks:
        return {
            "verdict": "revise",
            "overall_score": score,
            "reason": "Safety-content judge raised majority-confirmed blocking issue(s).",
            "revision_packet": _build_safety_only_packet(safety_blocks),
        }

    if iteration >= MAX_ITERATIONS:
        return {
            "verdict": "abort",
            "overall_score": score,
            "reason": f"Max revision iterations ({MAX_ITERATIONS}) reached.",
            "revision_packet": None,
        }

    # Collect floor-failing items across personas
    floor_items = _collect_floor_items(panel)
    blocking_items = _collect_blocking_items(panel)

    if not floor_items and not blocking_items and score >= ACCEPT_THRESHOLD:
        return {
            "verdict": "accept",
            "overall_score": score,
            "reason": f"Weighted score {score} >= {ACCEPT_THRESHOLD}; no floor failures.",
            "revision_packet": None,
        }

    packet = _build_packet(blocking_items + floor_items)
    return {
        "verdict": "revise",
        "overall_score": score,
        "reason": (
            f"Weighted score {score}; "
            f"{len(blocking_items)} blocking, {len(floor_items)} floor-fails."
        ),
        "revision_packet": packet,
    }


def _collect_blocking_items(panel: dict) -> list[dict]:
    items = []
    for persona_name, result in panel.items():
        if persona_name == "safety-content":
            continue  # handled separately
        for b in result.get("blocking_issues", []):
            if not b.get("majority"):
                continue
            items.append({
                "_priority": _persona_priority(persona_name),
                "_kind": "blocking",
                "persona": persona_name,
                "criterion": b.get("criterion"),
                "evidence_quote": b.get("evidence_quote", ""),
                "explanation": b.get("explanation", ""),
            })
    return items


def _collect_floor_items(panel: dict) -> list[dict]:
    items = []
    for persona_name, result in panel.items():
        scores = result.get("scores", {})
        for crit, sc in scores.items():
            if sc.get("score", 5) < CRITERION_FLOOR:
                items.append({
                    "_priority": _persona_priority(persona_name),
                    "_kind": "floor",
                    "persona": persona_name,
                    "criterion": crit,
                    "score": sc.get("score"),
                    "evidence_quote": sc.get("evidence_quote", ""),
                    "feedback_pool": result.get("actionable_feedback", []),
                })
    return items


def _build_packet(items: list[dict]) -> dict:
    items.sort(key=lambda x: x["_priority"])
    items = items[:MAX_PACKET_ITEMS]
    revs = []
    for i, it in enumerate(items, start=1):
        if it["_kind"] == "blocking":
            required = (
                f"Resolve the blocking '{it['criterion']}' flag from the "
                f"{it['persona']} judge. {it['explanation']}"
            )
            success = (
                f"On re-judging by {it['persona']}, the '{it['criterion']}' "
                f"criterion no longer scores 1, and is no longer flagged as a "
                f"blocking issue."
            )
        else:
            # Pull the most relevant actionable_feedback from this persona
            af_pool = it.get("feedback_pool", [])
            af_text = af_pool[0]["change"] if af_pool else (
                f"Improve '{it['criterion']}' beyond a score of {CRITERION_FLOOR-1}."
            )
            required = (
                f"Lift '{it['criterion']}' (currently {it.get('score','?')}) "
                f"per the {it['persona']} judge. Concrete change: {af_text}"
            )
            success = (
                f"On re-judging by {it['persona']}, '{it['criterion']}' "
                f"scores >= {CRITERION_FLOOR}."
            )
        revs.append({
            "id": f"REV-{i}",
            "priority": it["_priority"],
            "persona_source": it["persona"],
            "issue": f"[{it['_kind']}] {it['criterion']} (from {it['persona']})",
            "evidence_quote": it.get("evidence_quote", ""),
            "required_change": required,
            "success_criterion": success,
        })
    return {
        "revisions": revs,
        "constraints_to_preserve": [
            "Keep all named characters from the brief.",
            "Stay within +/- 15% of the length target.",
            "Preserve the structural archetype and voice unless the revision requires changing them.",
            "If a refrain was committed to, keep it (or a clearly-equivalent one) appearing 3+ times.",
        ],
    }


def _build_safety_only_packet(safety_blocks: list[dict]) -> dict:
    revs = []
    for i, b in enumerate(safety_blocks, start=1):
        revs.append({
            "id": f"REV-S{i}",
            "priority": 0,
            "persona_source": "safety-content",
            "issue": f"[SAFETY VETO] {b.get('criterion')}",
            "evidence_quote": b.get("evidence_quote", ""),
            "required_change": (
                f"Remove or rewrite the safety violation: {b.get('explanation','')}. "
                "Use Pixar-style off-screen / stylized framing if a heavy beat is "
                "still desired."
            ),
            "success_criterion": (
                "Safety judge no longer flags this criterion as a blocking issue."
            ),
        })
    return {
        "revisions": revs,
        "constraints_to_preserve": [
            "Keep the story's overall plot and characters.",
            "Only minimal targeted changes to address the safety issue.",
        ],
    }

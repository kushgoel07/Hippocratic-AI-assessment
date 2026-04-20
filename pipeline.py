"""
Pipeline orchestrator.

Flow:

  1. Categorize the user input -> brief
  2. Variation engine picks archetype/spice/voice/anti-cliches
  3. Storyteller writes draft v1
  4. Judge panel evaluates (9 personas, n=3 each, parallel)
  5. Aggregator decides accept / revise / abort
  6. If revise:
       - Build revision packet
       - Storyteller produces draft v2 + change-log
       - Verifier confirms each REV-X is actually addressed
       - Loop: re-judge, re-aggregate (max 3 iterations)
  7. Returns the final story plus a full transcript for inspection

Persistence: each run writes its full transcript (brief, variation,
all drafts, all panel results, all packets, all verifier outputs,
final decision) to runs/<timestamp>/.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from agents.aggregator import MAX_ITERATIONS, decide, overall_score
from agents.categorizer import categorize
from agents.judge import run_panel
from agents.storyteller import revise_story, write_story
from agents.variation import pick_variation
from agents.verifier import verify

RUNS_DIR = os.path.join(os.path.dirname(__file__), "runs")


def _new_run_dir() -> str:
    ts = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(RUNS_DIR, ts)
    os.makedirs(path, exist_ok=True)
    return path


def _save(run_dir: str, name: str, data) -> None:
    path = os.path.join(run_dir, name)
    if isinstance(data, str):
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)
    else:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)


def generate_story(
    user_input: str,
    *,
    verbose: bool = True,
    progress_callback=None,
    enabled_personas: list[str] | None = None,
    user_age_range: tuple[int, int] | None = None,
    user_reading_level: str | None = None,
) -> dict:
    run_dir = _new_run_dir()
    transcript: dict = {
        "user_input": user_input,
        "iterations": [],
        "final": None,
    }
    t0 = time.time()

    def log(msg: str) -> None:
        if verbose:
            print(msg, flush=True)

    def progress(stage: str, fraction: float, detail: str = "") -> None:
        if progress_callback is not None:
            try:
                progress_callback(stage, fraction, detail)
            except Exception:
                pass

    try:
        progress("categorizing", 0.04, "understanding the request")
        log("[1/4] Categorizing request...")
        brief = categorize(
            user_input,
            user_age_range=user_age_range,
            user_reading_level=user_reading_level,
        )
        _save(run_dir, "01_brief.json", brief)
        transcript["brief"] = brief

        progress("variation", 0.14, "choosing structural archetype + voice")
        log("[2/4] Picking story variation (archetype/spice/voice/anti-cliches)...")
        variation = pick_variation(brief)
        _save(run_dir, "02_variation.json", variation)
        transcript["variation"] = variation

        log(
            f"      -> archetype={variation['structural_archetype']}, "
            f"voice={variation['voice']}, "
            f"spices={variation['narrative_spices']}"
        )

        progress("storyteller", 0.22, f"writing draft (target ~{brief['length_target_words']} words)")
        log("[3/4] Storyteller drafting v1...")
        story = write_story(brief, variation)
        _save(run_dir, "03_story_v1.json", story)

        # Each iteration moves the bar through this fraction window
        # Iter 1 covers a wider window because most stories accept on v1
        iter_windows = [
            (0.40, 0.85),   # v1
            (0.86, 0.93),   # v2
            (0.93, 0.98),   # v3
            (0.98, 0.99),   # v4 (rarely reached)
        ]

        # Background pool for the verifier. The verifier output is logged but
        # is NOT consumed by decide() in the next iteration, so it can run in
        # parallel with the next judge panel instead of blocking the loop.
        # Saves ~one round-trip per revision iteration.
        verifier_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="verifier")
        verifier_pending: tuple[dict, "Future", int] | None = None

        try:
            for iteration in range(1, MAX_ITERATIONS + 2):
                window = iter_windows[min(iteration - 1, len(iter_windows) - 1)]
                base, top = window

                log(f"[4/4] Judging draft v{iteration} (personas in parallel)...")
                progress("judging", base, f"draft v{iteration}: starting judge panel")

                def on_done(name: str, completed: int, total: int, _it=iteration, _b=base, _t=top) -> None:
                    judge_top = _b + (_t - _b) * 0.70
                    f = _b + (judge_top - _b) * (completed / max(total, 1))
                    progress("judging", f, f"v{_it}: {completed}/{total} judges done (just finished {name})")

                panel = run_panel(
                    story,
                    brief,
                    enabled_personas=enabled_personas,
                    on_persona_done=on_done,
                )
                _save(run_dir, f"04_panel_v{iteration}.json", panel)

                # Collect any verifier result that was running in the background
                # alongside this judge round (verifies the revision that produced
                # this iteration's story).
                if verifier_pending is not None:
                    prev_record, fut, prev_iter = verifier_pending
                    verifier_out = fut.result()
                    _save(run_dir, f"07_verifier_v{prev_iter + 1}.json", verifier_out)
                    prev_record["verifier"] = verifier_out
                    if not verifier_out.get("overall_pass", False):
                        log("      verifier FAILED on previous revision (didn't fully address all REV items).")
                    verifier_pending = None

                decision = decide(panel, iteration)
                _save(run_dir, f"05_decision_v{iteration}.json", decision)
                progress("deciding", base + (top - base) * 0.75,
                         f"v{iteration}: verdict {decision['verdict']} (score {decision['overall_score']})")
                log(f"      verdict: {decision['verdict']}  score: {decision['overall_score']}")

                iter_record = {
                    "iteration": iteration,
                    "story": story,
                    "panel": panel,
                    "decision": decision,
                }
                transcript["iterations"].append(iter_record)

                if decision["verdict"] == "accept":
                    break
                if decision["verdict"] == "abort":
                    log("      max iterations hit; returning best draft so far.")
                    break

                log(f"      revising (iteration {iteration} -> {iteration + 1}); "
                    f"{len(decision['revision_packet']['revisions'])} REV item(s).")
                progress("revising", base + (top - base) * 0.85,
                         f"revising v{iteration} -> v{iteration + 1}")
                previous_story = story
                story = revise_story(brief, variation, previous_story, decision["revision_packet"])
                _save(run_dir, f"06_story_v{iteration + 1}.json", story)
                iter_record["revised_story"] = story

                # Kick off the verifier in the background. Its result will be
                # collected at the start of the next iteration's loop body
                # (after that iteration's judge panel), giving us a round-trip
                # of overlap for free.
                progress("verifying", base + (top - base) * 0.92,
                         f"verifying revision v{iteration + 1} in background")
                log("      verifying revision (in background)...")
                fut = verifier_pool.submit(
                    verify, brief, previous_story, decision["revision_packet"], story,
                )
                verifier_pending = (iter_record, fut, iteration)

            # Loop exited (accept/abort). Wait for any still-pending verifier so
            # the transcript and run_dir are complete before we return.
            if verifier_pending is not None:
                prev_record, fut, prev_iter = verifier_pending
                verifier_out = fut.result()
                _save(run_dir, f"07_verifier_v{prev_iter + 1}.json", verifier_out)
                prev_record["verifier"] = verifier_out
                verifier_pending = None
        finally:
            verifier_pool.shutdown(wait=True)

        # Final
        final = {
            "title": story["title"],
            "body": story["body"],
            "refrain_or_motif": story.get("refrain_or_motif", ""),
            "read_aloud_notes": story.get("read_aloud_notes", ""),
            "iterations_used": len(transcript["iterations"]),
            "final_score": overall_score(transcript["iterations"][-1]["panel"]),
            "verdict": transcript["iterations"][-1]["decision"]["verdict"],
            "wallclock_seconds": round(time.time() - t0, 1),
            "run_dir": run_dir,
            "brief_summary": _brief_summary(brief),
            "variation": variation,
        }
        transcript["final"] = final
        _save(run_dir, "08_final.json", final)
        progress("done", 1.0, "story ready")
        return transcript
    except Exception as e:
        traceback.print_exc()
        _save(run_dir, "ERROR.txt", traceback.format_exc())
        raise


def _brief_summary(brief: dict) -> dict:
    return {
        "genre_blend": brief["genre_blend"],
        "tone_blend": brief["tone_blend"],
        "soft_age_lean": brief["soft_age_lean"],
        "age_range": brief.get("age_range", {"min": 5, "max": 10}),
        "reading_level": brief.get("reading_level", "auto"),
        "darkness_dial": brief["darkness_dial"],
        "humor_dial": brief["humor_dial"],
        "stakes_dial": brief["stakes_dial"],
        "transformations_applied": brief.get("transformations_applied", []),
    }


def revise_with_user_feedback(
    transcript: dict,
    user_feedback: str,
    *,
    progress_callback=None,
    enabled_personas: list[str] | None = None,
) -> dict:
    """
    User-feedback turn after the auto-loop completes. Routes the user's
    request through the same packet+verifier path, treating the user's
    feedback as a single REV-U item.
    """
    if not user_feedback.strip():
        return transcript

    def progress(stage: str, fraction: float, detail: str = "") -> None:
        if progress_callback is not None:
            try:
                progress_callback(stage, fraction, detail)
            except Exception:
                pass

    brief = transcript["brief"]
    variation = transcript["variation"]
    last = transcript["iterations"][-1]
    previous_story = last.get("revised_story") or last["story"]

    packet = {
        "revisions": [{
            "id": "REV-U1",
            "priority": -1,  # user feedback trumps auto-judges
            "persona_source": "user",
            "issue": "[USER FEEDBACK] direct request from the reader",
            "evidence_quote": "",
            "required_change": user_feedback.strip(),
            "success_criterion": (
                "The revised story visibly addresses the user's feedback in a "
                "way the user would recognize."
            ),
        }],
        "constraints_to_preserve": [
            "Keep all named characters from the brief.",
            "Keep the title style.",
            "Keep the tone and voice unless the user feedback asks otherwise.",
        ],
    }

    progress("revising", 0.10, "applying your feedback")
    print("[user-feedback] revising per your feedback...", flush=True)
    revised = revise_story(brief, variation, previous_story, packet)
    progress("verifying", 0.45, "checking your feedback was actually addressed")
    print("[user-feedback] verifying that your feedback was addressed...", flush=True)
    verifier_out = verify(brief, previous_story, packet, revised)
    progress("rejudging", 0.55, "re-judging final draft")
    print("[user-feedback] re-judging final draft...", flush=True)

    def on_done(name, completed, total):
        f = 0.55 + 0.40 * (completed / max(total, 1))
        progress("rejudging", f, f"{completed}/{total} judges done (just finished {name})")

    panel = run_panel(
        revised,
        brief,
        enabled_personas=enabled_personas,
        on_persona_done=on_done,
    )

    run_dir = transcript["final"]["run_dir"]
    iter_idx = len(transcript["iterations"]) + 1
    _save(run_dir, f"09_user_packet_v{iter_idx}.json", packet)
    _save(run_dir, f"10_user_revised_v{iter_idx}.json", revised)
    _save(run_dir, f"11_user_verifier_v{iter_idx}.json", verifier_out)
    _save(run_dir, f"12_user_panel_v{iter_idx}.json", panel)

    transcript["iterations"].append({
        "iteration": iter_idx,
        "story": previous_story,
        "revised_story": revised,
        "verifier": verifier_out,
        "panel": panel,
        "decision": {
            "verdict": "user-feedback",
            "overall_score": overall_score(panel),
            "reason": "User feedback turn",
        },
        "user_feedback": user_feedback,
    })
    transcript["final"]["title"] = revised["title"]
    transcript["final"]["body"] = revised["body"]
    transcript["final"]["refrain_or_motif"] = revised.get("refrain_or_motif", "")
    transcript["final"]["read_aloud_notes"] = revised.get("read_aloud_notes", "")
    transcript["final"]["iterations_used"] = iter_idx
    transcript["final"]["final_score"] = overall_score(panel)
    _save(run_dir, "08_final.json", transcript["final"])
    progress("done", 1.0, "revision ready")
    return transcript

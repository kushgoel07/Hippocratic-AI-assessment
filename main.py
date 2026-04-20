"""
Hippocratic AI bedtime-story generator.

Usage:
  1) put your OpenAI API key in .env
  2) pip install -r requirements.txt
  3) python main.py

The pipeline is:

  user request
      -> categorizer (genre blend %, dials, soft age lean)
      -> variation engine (archetype + spice + voice + anti-cliches)
      -> storyteller (Pixar/Disney/DreamWorks craft doctrine)
      -> 9-persona judge panel (n=3 self-consistency, parallel)
      -> aggregator (accept / revise / abort)
      -> [if revise] revision packet -> storyteller -> verifier -> loop
      -> final story
      -> optional user-feedback turn (verified through the same loop)

Every run is also written to runs/<timestamp>/ for inspection.

------------------------------------------------------------------
WHAT I WOULD BUILD NEXT IF I HAD 2 MORE HOURS
------------------------------------------------------------------

I would add three things, in order of impact:

1) STORY-DIVERSITY LEDGER. Persist (archetype, spice, voice) tuples
   from recent runs and bias the variation engine away from recent
   repeats, so a session of multiple stories doesn't start to feel
   same-y. Cheap to add: just a small JSON file in runs/ that the
   variation engine reads to avoid recently-used combinations.

2) ILLUSTRATION-PROMPT SIDE-CHANNEL. After the story is final, emit
   a per-scene image-prompt list (4-6 prompts) using the refrain/motif
   and key sensory details so the story could be paired with image
   generation downstream. Children's stories live or die by their
   pictures and this would close the loop with a real shipping
   experience.

3) DELTA-JUDGE FOR REVISIONS. Today, after each revision we re-run
   the full 9-persona panel (with n=3). For revisions specifically, a
   single "delta judge" would compare v(n) vs v(n+1), confirm the
   targeted issues moved up, and explicitly check that no other
   criterion regressed by more than 1. Significantly cheaper than a
   full re-judge, and it directly catches the failure mode where a
   revision fixes one thing and breaks another.
------------------------------------------------------------------
"""
from __future__ import annotations

import json
import sys

from pipeline import generate_story, revise_with_user_feedback


def _print_story(final: dict) -> None:
    print()
    print("=" * 72)
    print(final["title"])
    print("=" * 72)
    print()
    print(final["body"])
    print()
    print("-" * 72)
    if final.get("refrain_or_motif"):
        print(f"Refrain / motif: {final['refrain_or_motif']}")
    if final.get("read_aloud_notes"):
        print(f"Read-aloud notes: {final['read_aloud_notes']}")
    print(
        f"[score: {final['final_score']}/5  "
        f"iterations: {final['iterations_used']}  "
        f"verdict: {final['verdict']}  "
        f"time: {final['wallclock_seconds']}s]"
    )
    print(f"[full transcript saved to: {final['run_dir']}]")
    print("-" * 72)


def main() -> None:
    user_input = input("What kind of story do you want to hear? ").strip()
    if not user_input:
        user_input = "A story about a girl named Alice and her best friend Bob, who happens to be a cat."
        print(f"(no input given; using the example: {user_input!r})")

    transcript = generate_story(user_input, verbose=True)
    _print_story(transcript["final"])

    # User-feedback turn (post-story). Loops until the user is done.
    while True:
        try:
            fb = input(
                "\nWould you like to change anything? "
                "(e.g. 'make it funnier', 'add a dragon', or press Enter to finish): "
            ).strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not fb:
            break
        transcript = revise_with_user_feedback(transcript, fb)
        _print_story(transcript["final"])

    print("\nGoodnight!")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(1)

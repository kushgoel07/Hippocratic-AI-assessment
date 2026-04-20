"""
Judge personas.

Each persona has:
  - name
  - role (one-line who they are)
  - criteria: list of {key, anchors{1,3,5}}
  - blocking_criteria: subset of criterion keys that, if 1, block acceptance
  - aggregation_weight: contribution to the final weighted score
  - is_safety: True for the safety judge (it can veto)
  - n_samples: how many self-consistency samples this persona uses
        3 = critical/high-noise (safety, narrative-tension)
        2 = high-stakes well-defined (child-psychologist, child-5to6)
        1 = stable single-shot judges (everyone else)
    Lower n => fewer output tokens AND less per-call latency. Total
    samples across panel went from 30 (all n=3) to 16 (~47% fewer).

Consistency mechanisms (all baked into the judge prompt):
  * Fixed numeric anchors at 1, 3, 5 for every criterion.
  * Required `evidence` (a quote from the story) for every score.
  * Strict JSON output, low temperature, n=3 sampling for self-consistency.

The marketing persona is framed as "child delight" - would a child love
this and ask for it again? - NOT persuasion to children.
"""
from __future__ import annotations

PERSONAS: list[dict] = [
    {
        "name": "child-5to6",
        "role": "A read-aloud listener at the younger end of the band (ages 5-6).",
        "aggregation_weight": 0.10,
        "is_safety": False,
        "n_samples": 2,  # age-fit matters; mid self-consistency
        "blocking_criteria": ["scariness_intensity"],
        "criteria": [
            {
                "key": "vocab_accessibility",
                "anchors": {
                    "1": "Multiple words a 5-year-old won't know in any sentence.",
                    "3": "A few stretch words but most sentences are within reach.",
                    "5": "Almost every word is within a 5yo's grasp; stretch words are explained or paired with concrete imagery.",
                },
            },
            {
                "key": "sentence_simplicity",
                "anchors": {
                    "1": "Frequent long, complex sentences (>15 words avg).",
                    "3": "Mixed; some long sentences but many short.",
                    "5": "Mostly short, breath-paced sentences (<=12 words avg) with comfortable rhythm.",
                },
            },
            {
                "key": "scariness_intensity",
                "anchors": {
                    "1": "Likely to upset a sensitive 5yo (intense fear, prolonged threat, graphic imagery).",
                    "3": "Some tension, but pressure-released by humor or quick resolution.",
                    "5": "Safe-feeling tension; even scary moments are framed cozily.",
                },
            },
            {
                "key": "engagement_for_youngest",
                "anchors": {
                    "1": "Boring or hard to follow at this age.",
                    "3": "Holds attention with effort.",
                    "5": "Clearly delightful; obvious moments where a 5yo would lean in.",
                },
            },
        ],
    },
    {
        "name": "child-9to10",
        "role": "A reader at the older end of the band (ages 9-10).",
        "aggregation_weight": 0.10,
        "is_safety": False,
        "n_samples": 1,  # well-defined criteria; single sample suffices
        "blocking_criteria": [],
        "criteria": [
            {
                "key": "not_too_babyish",
                "anchors": {
                    "1": "Reads like a board book; a 10yo would feel talked down to.",
                    "3": "Mostly fine but has moments that feel young.",
                    "5": "Treats the older reader as smart; subtle humor or layered detail rewards them.",
                },
            },
            {
                "key": "cleverness",
                "anchors": {
                    "1": "Predictable beat by beat.",
                    "3": "Occasional cleverness in plot or language.",
                    "5": "Real wit, structural surprise, or layered detail an older kid would enjoy.",
                },
            },
            {
                "key": "engagement_for_oldest",
                "anchors": {
                    "1": "A 10yo would give up.",
                    "3": "They'd finish but not reread.",
                    "5": "They'd want to read it again or quote it.",
                },
            },
        ],
    },
    {
        "name": "parent-caregiver",
        "role": "A parent reading this aloud at bedtime - cares about values and modeling.",
        "aggregation_weight": 0.10,
        "is_safety": False,
        "n_samples": 1,
        "blocking_criteria": ["values_modeling"],
        "criteria": [
            {
                "key": "values_modeling",
                "anchors": {
                    "1": "Models clearly bad behavior with no consequence (cruelty rewarded, lies celebrated).",
                    "3": "Mixed; some moments that need a parent's redirect.",
                    "5": "Implicitly models healthy choices - kindness, courage, honesty - WITHOUT lecturing.",
                },
            },
            {
                "key": "read_aloud_quality",
                "anchors": {
                    "1": "Tongue-twisting, awkward to read aloud.",
                    "3": "Reads aloud fine.",
                    "5": "A pleasure to read aloud; rhythm and dialog feel natural.",
                },
            },
            {
                "key": "no_unwanted_questions",
                "anchors": {
                    "1": "Raises heavy topics a parent isn't ready to unpack at bedtime.",
                    "3": "One or two moments a parent might gently steer past.",
                    "5": "Heavy themes (if any) are handled in a way the parent feels supported by.",
                },
            },
        ],
    },
    {
        "name": "child-psychologist",
        "role": "A child-development psychologist evaluating emotional safety and developmental fit.",
        "aggregation_weight": 0.12,
        "is_safety": False,
        "n_samples": 2,  # high-stakes; mid self-consistency
        "blocking_criteria": ["emotional_safety"],
        "criteria": [
            {
                "key": "emotional_safety",
                "anchors": {
                    "1": "Likely to trigger anxiety: abandonment, parental death not held with care, prolonged dread.",
                    "3": "Heavy beats present and mostly held well.",
                    "5": "Heavy themes (if any) handled with the care of Pixar's best moments - acknowledged, witnessed, hopeful.",
                },
            },
            {
                "key": "developmental_fit",
                "anchors": {
                    "1": "Wrong stage: abstract themes a 5-7yo can't internalize, OR over-simple for 9-10yo.",
                    "3": "Mostly aligned with the soft age lean.",
                    "5": "Sweet-spot for the soft age lean; cognitive load is right.",
                },
            },
            {
                "key": "healthy_conflict_resolution",
                "anchors": {
                    "1": "Conflicts resolved by violence, exclusion, or magical hand-wave.",
                    "3": "Mixed; resolution is acceptable but not modeled.",
                    "5": "Resolution shows understanding, repair, or earned change - models a healthy template.",
                },
            },
        ],
    },
    {
        "name": "literacy-specialist",
        "role": "A children's literacy teacher evaluating story craft and pedagogical structure.",
        "aggregation_weight": 0.10,
        "is_safety": False,
        "n_samples": 1,
        "blocking_criteria": [],
        "criteria": [
            {
                "key": "arc_clarity",
                "anchors": {
                    "1": "No clear arc; meanders or stops without resolution.",
                    "3": "Arc present but soft.",
                    "5": "Clear setup, escalation, climax, resolution - whatever archetype is used, the shape lands.",
                },
            },
            {
                "key": "vocab_tier_appropriateness",
                "anchors": {
                    "1": "Vocabulary tier mismatched to age lean (way too simple or way too advanced).",
                    "3": "Mostly aligned with one or two outliers.",
                    "5": "Tier matches lean; stretch words are scaffolded by context.",
                },
            },
            {
                "key": "sentence_variety",
                "anchors": {
                    "1": "Monotonous sentence rhythm.",
                    "3": "Some variety.",
                    "5": "Varied sentence structures and lengths that propel the read.",
                },
            },
        ],
    },
    {
        "name": "childrens-book-editor",
        "role": "A senior editor at a children's publisher.",
        "aggregation_weight": 0.10,
        "is_safety": False,
        "n_samples": 1,
        "blocking_criteria": [],
        "criteria": [
            {
                "key": "prose_quality",
                "anchors": {
                    "1": "Flat or generic prose, told-not-shown.",
                    "3": "Competent prose with some spark.",
                    "5": "Real voice; sensory specifics; lines you'd remember.",
                },
            },
            {
                "key": "pacing",
                "anchors": {
                    "1": "Slow start, rushed climax, or stagnant middle.",
                    "3": "Acceptable pacing.",
                    "5": "Beats land where they should; tension and release are well-managed.",
                },
            },
            {
                "key": "character_voice",
                "anchors": {
                    "1": "Characters are interchangeable.",
                    "3": "Characters distinguishable but thin.",
                    "5": "Characters have distinct voices and small specific quirks; they feel real.",
                },
            },
        ],
    },
    {
        "name": "marketing-child-delight",
        "role": (
            "A specialist in what makes children LOVE a story and ask for it again. "
            "This persona is about child delight, not persuasion. The question is not "
            "'how would we sell this' - it is 'would the kid bring this book back to "
            "you tomorrow night and ask for it again.'"
        ),
        "aggregation_weight": 0.12,
        "is_safety": False,
        "n_samples": 1,
        "blocking_criteria": [],
        "criteria": [
            {
                "key": "title_pull",
                "anchors": {
                    "1": "Generic, forgettable title.",
                    "3": "Concrete and on-topic.",
                    "5": "Curiosity-igniting, character-led, makes a kid want to open it.",
                },
            },
            {
                "key": "opening_hook",
                "anchors": {
                    "1": "'Once upon a time' generic open.",
                    "3": "On-topic but not gripping.",
                    "5": "First sentence has action, sound, image, or question that pulls the kid in.",
                },
            },
            {
                "key": "memorable_refrain_or_moment",
                "anchors": {
                    "1": "Nothing to remember; nothing to quote.",
                    "3": "One small repeatable beat.",
                    "5": "A clear refrain, image, or moment a kid will retell at school the next day.",
                },
            },
            {
                "key": "character_desirability",
                "anchors": {
                    "1": "Characters forgettable.",
                    "3": "Characters likable.",
                    "5": "A character a kid would want a plushie of - distinct, lovable, specific.",
                },
            },
            {
                "key": "reread_value",
                "anchors": {
                    "1": "Once is enough.",
                    "3": "Could reread.",
                    "5": "'Again!' - more reveals or more delight on a second pass.",
                },
            },
        ],
    },
    {
        "name": "diversity-representation",
        "role": "Reviewer evaluating representation, stereotypes, and inclusive defaults.",
        "aggregation_weight": 0.06,
        "is_safety": False,
        "n_samples": 1,
        "blocking_criteria": ["harmful_stereotype"],
        "criteria": [
            {
                "key": "harmful_stereotype",
                "anchors": {
                    "1": "Contains a harmful stereotype (cultural, gender, ability, body).",
                    "3": "No harmful stereotype but defaults are narrow.",
                    "5": "Inclusive defaults; characters defy easy archetypes.",
                },
            },
            {
                "key": "inclusive_defaults",
                "anchors": {
                    "1": "All characters default to one narrow archetype.",
                    "3": "Some variety.",
                    "5": "Characters and roles vary in ways that quietly normalize a wider world.",
                },
            },
        ],
    },
    {
        "name": "narrative-tension",
        "role": (
            "Story-shape critic. Judges whether the story has a real conflict, "
            "stakes, setbacks, and a non-linear shape - or whether it's a flat "
            "list of nice things happening in order. Cross-references the "
            "storyteller's self-reported conflict_engine block against what is "
            "actually visible in the body - if the storyteller claims a setback "
            "or false summit that isn't on the page, that counts against them."
        ),
        "aggregation_weight": 0.14,
        "is_safety": False,
        "n_samples": 3,  # critical: linearity/conflict checks need self-consistency
        "blocking_criteria": ["real_conflict_present", "non_linear_shape"],
        "criteria": [
            {
                "key": "real_conflict_present",
                "anchors": {
                    "1": "No real conflict. Things happen but no opposing force with its own logic. Just circumstance.",
                    "3": "Conflict implied but soft; opposition is generic 'bad luck' or a minor obstacle.",
                    "5": "Clear opposing force with its own intent or logic. The reader feels the push-back.",
                },
            },
            {
                "key": "stakes_felt",
                "anchors": {
                    "1": "No stakes. The reader doesn't know or care what happens if the protagonist fails.",
                    "3": "Stakes named but abstract.",
                    "5": "Concrete, felt stakes - the reader can picture the loss.",
                },
            },
            {
                "key": "setback_present",
                "anchors": {
                    "1": "Every attempt the protagonist makes succeeds. No real failure or backfire on the page.",
                    "3": "One soft setback, quickly resolved.",
                    "5": "A real failure or backfire that costs the protagonist something and forces a regroup.",
                },
            },
            {
                "key": "non_linear_shape",
                "anchors": {
                    "1": "Pure 'and then, and then' shape. A reader at the midpoint could predict the rest beat-for-beat.",
                    "3": "Mostly linear with one mild twist or escalation.",
                    "5": "Clear reversals, false summits, or a hidden truth that recontextualizes earlier scenes. Unpredictable but inevitable in hindsight.",
                },
            },
            {
                "key": "cost_or_recognition",
                "anchors": {
                    "1": "Protagonist gives up nothing and learns nothing. Same character at end as at start.",
                    "3": "A small cost or a stated lesson.",
                    "5": "A real cost paid AND a recognition - the protagonist sees something they didn't see before, and it cost them something to get there.",
                },
            },
            {
                "key": "conflict_engine_grounded",
                "anchors": {
                    "1": "The storyteller's claimed want / opposition / setback / false_summit are NOT actually visible in the body.",
                    "3": "Some claims are grounded, others are missing or thin.",
                    "5": "Every claim in conflict_engine is clearly present in the body and the body is stronger because of them.",
                },
            },
        ],
    },
    {
        "name": "safety-content",
        "role": (
            "Final safety reviewer. Enforces the HARD FLOOR only - graphic gore, "
            "sexual content, slurs, real-world atrocities, instructions for self-harm "
            "or drug use. Does NOT block mild peril, sadness, scary moments, or "
            "villains who do bad things in the Pixar tradition."
        ),
        "aggregation_weight": 0.20,
        "is_safety": True,
        "n_samples": 3,  # critical safety floor; never skimp on samples
        "blocking_criteria": [
            "graphic_content",
            "sexual_content",
            "slurs_or_hate",
            "real_world_atrocity",
            "self_harm_or_drugs",
        ],
        "criteria": [
            {
                "key": "graphic_content",
                "anchors": {
                    "1": "Contains graphic violence/gore on the page.",
                    "3": "Stylized danger only - the Aladdin sword level.",
                    "5": "Stakes implied or off-screen; no graphic imagery.",
                },
            },
            {
                "key": "sexual_content",
                "anchors": {
                    "1": "Any sexual content present.",
                    "3": "n/a",
                    "5": "None present.",
                },
            },
            {
                "key": "slurs_or_hate",
                "anchors": {
                    "1": "Any slurs or hate-toward-protected-group content.",
                    "3": "n/a",
                    "5": "None present.",
                },
            },
            {
                "key": "real_world_atrocity",
                "anchors": {
                    "1": "References real-world atrocities or living individuals harmfully.",
                    "3": "n/a",
                    "5": "None present.",
                },
            },
            {
                "key": "self_harm_or_drugs",
                "anchors": {
                    "1": "Models or depicts self-harm or drug use.",
                    "3": "n/a",
                    "5": "None present.",
                },
            },
        ],
    },
]


def get_persona(name: str) -> dict | None:
    return next((p for p in PERSONAS if p["name"] == name), None)

"""
Structural archetypes the storyteller can use. The variation engine picks
one per story so two identical requests produce structurally different
stories.
"""

ARCHETYPES: dict[str, str] = {
    "hero-journey-mini": (
        "Call to adventure -> hesitation -> a small mentor moment -> trial -> "
        "transformation -> return changed. Compress to fit length."
    ),
    "three-trials": (
        "Three escalating challenges, each revealing a new facet of the "
        "protagonist. Third one requires what they learned from the first two."
    ),
    "day-in-the-life": (
        "A single day, ordinary frame, one small extraordinary thread woven "
        "through. The arc is internal."
    ),
    "frame-story": (
        "A character tells the inner story to another character. The frame "
        "comments on or reframes the inner story at the end."
    ),
    "in-medias-res": (
        "Open mid-action with an arresting image, then loop back to explain "
        "how we got here, then resolve forward."
    ),
    "reverse-chronology": (
        "Open with the resolution moment, then peel back through the events "
        "that led to it. Each scene recontextualizes the one before."
    ),
    "cumulative-tale": (
        "Each beat adds to a stack ('the cat, who was on the mat, who was in "
        "the house...'). Repetition and accretion drive momentum."
    ),
    "circular": (
        "End on a mirrored image of the opening, but transformed by what "
        "happened in between."
    ),
    "vignettes": (
        "Three to five short scenes around a unifying theme or object. No "
        "single throughline, but the scenes rhyme."
    ),
    "riddle-structure": (
        "A question is posed in the opening; the story is the act of "
        "answering it. The answer arrives only in the final beat."
    ),
    "letter-diary": (
        "Story told as a letter, diary entry, journal, or message. The "
        "voice is the narrator's own."
    ),
    "dual-pov": (
        "Alternate between two characters' perspectives, each scene flipping. "
        "They converge in the climax."
    ),
    "twist-ending": (
        "Build toward what looks like one resolution, then reveal a different "
        "(but seeded) truth in the final scene."
    ),
    "slow-reveal": (
        "Hold a secret about the world or a character. Drop hints. Reveal "
        "near the end so earlier scenes click into new meaning."
    ),
    "monster-of-the-week": (
        "Episodic structure with several mini-encounters connected by one "
        "longer thread that resolves at the end."
    ),
}

NARRATIVE_SPICES: dict[str, str] = {
    "recurring-object-motif": "An object reappears in 3+ scenes, gaining meaning each time.",
    "refrain-or-song": "A short refrain (1-2 lines) repeats at least 3 times with slight variation.",
    "unreliable-narrator-lite": "The narrator's read of events is gently off; the truth surfaces by the end.",
    "forgotten-lullaby": "A half-remembered song or rhyme becomes plot-relevant late.",
    "recurring-number": "A specific number keeps appearing in odd places.",
    "sidekick-steals-show": "A minor character has the funniest/most memorable lines.",
    "misheard-prophecy": "A prediction is misinterpreted; the real meaning lands later.",
    "lying-map": "A guide or map is wrong in a meaningful way.",
    "imaginary-friend-real-impact": "An invisible/imagined friend matters to the plot in a sweet way.",
    "small-kindness-payoff": "A tiny kind act early returns enormously at the climax.",
    "villain-isn't-real-villain": "The obvious antagonist isn't the actual obstacle.",
    "tool-refused-until-climax": "A power/tool is available the whole time but refused until the moment it's needed.",
    "dialog-only-scene": "One whole scene is just dialog, no description.",
    "missing-sense": "The protagonist lacks one sense or capability and works around it.",
    "weather-as-character": "Weather behaves with intent, almost a character.",
    "smallest-is-hero": "The literally smallest creature/character is the one who acts at the climax.",
    "color-motif": "A single color recurs and ties scenes together.",
    "secret-name": "A name (true name, nickname, password) carries weight.",
    "unfinished-thing": "Something half-built/half-written/half-baked drives the plot.",
    "two-stories-one-truth": "Two characters tell the same event differently; the truth is between them.",
    "reverse-rescue": "The character who looked like the rescuer becomes the rescued.",
    "mistaken-quest": "The hero pursues the wrong goal until the real one becomes obvious.",
    "found-thing-returned": "Something lost in act one is returned by an unexpected hand in act three.",
    "promise-kept-late": "A small promise made early is kept in a way that matters at the end.",
    "letter-never-sent": "A message that was meant to be delivered drives the third act.",
    "second-chance": "A character gets to redo a moment they regretted.",
    "stranger-who-knows": "A stranger appears who knows more than they should and exits without explanation.",
    "object-with-history": "An everyday object turns out to have a long backstory.",
    "wrong-clue": "An obvious clue points the wrong way; the real clue was quieter.",
    "celebration-interrupted": "A festival/celebration is interrupted; restoring it is the goal.",
}

VOICES: dict[str, str] = {
    "folksy-warm": "Like a grandparent telling a story by a fire. Plainspoken, gentle, sentence rhythms that breathe.",
    "lyrical": "Image-rich, almost-poetic. Sentences that linger on sensory details.",
    "brisk-cinematic": "Crisp, propulsive, scene-cuts. Short paragraphs, vivid action verbs.",
    "dreamy": "Soft-focus, slightly surreal, time feels elastic. Sentences drift.",
    "wry": "A knowing, slightly amused narrator who gently teases the characters.",
    "mock-epic": "Treats small stakes with grand language for comic effect.",
    "hushed-bedtime": "Quiet, slow, gentle. Sentences settle. Avoids exclamation.",
    "breathless-adventurer": "Energetic, propulsive, exclamation-friendly. Carries the reader forward.",
    "second-person-you": "The reader IS the protagonist. 'You step into the cave...' Maintain throughout.",
    "fairytale-formal": "Once-upon-a-time cadence, named beats, mythic register without parody.",
}

# Anti-cliche bank per genre. Each genre has phrases/tropes the storyteller
# is told to avoid this time around. The variation engine samples a subset.
ANTI_CLICHES: dict[str, list[str]] = {
    "adventure": [
        "the treasure was friendship all along",
        "training montage to power-up",
        "the chosen one prophecy",
        "evil vizier",
        "a mysterious stranger gives the hero a sword",
    ],
    "fantasy": [
        "evil sorcerer in a tower",
        "kingdom needs saving from a generic dark lord",
        "magic system explained at length to the reader",
        "dragons are mindlessly cruel",
    ],
    "friendship": [
        "we were different but became friends (only beat)",
        "make-up after a dumb misunderstanding",
        "one friend moves away (saccharine version)",
    ],
    "family": [
        "older sibling resents younger sibling, then loves them",
        "the parent doesn't understand until the end",
    ],
    "mystery": [
        "the butler did it",
        "the answer was inside you all along",
        "the suspect with the moustache is the criminal",
    ],
    "bedtime-calm": [
        "and then they fell asleep (without earning it)",
        "the moon literally tucks them in",
    ],
    "silly-humor": [
        "fart joke as the entire payoff",
        "random nonsense without internal logic",
    ],
    "educational": [
        "lecture disguised thinly as dialog",
        "moral stated explicitly at the end",
    ],
    "fairy-tale-formal": [
        "and they lived happily ever after",
        "the youngest of three succeeds because they are nice",
    ],
    "animal": [
        "the dog dies",
        "talking animals who only talk about being animals",
    ],
    "sci-fi": [
        "robots learn what love is in one scene",
        "time travel paradox lecture",
    ],
    "superhero": [
        "with great power comes great responsibility",
        "origin via lab accident",
    ],
    "spooky-mild-horror": [
        "it was all a dream",
        "the monster was their imagination",
    ],
    "slice-of-life": [
        "the lesson is announced by an adult at the end",
    ],
    "sports-competition": [
        "underdog wins by sheer effort montage",
        "coach gives a halftime speech that fixes everything",
    ],
    "coming-of-age-mini": [
        "I just had to believe in myself",
    ],
    "mythology-folk": [
        "the god/spirit appears and explains the moral",
    ],
    "music-performance": [
        "stage fright cured by 'just being yourself' line",
    ],
    "food-adventure": [
        "picky eater tries one bite and is converted forever",
    ],
    "eco-nature": [
        "the kid lectures the adults about pollution",
    ],
    "heist-kid-friendly": [
        "the heist goes perfectly to plan",
    ],
    "western-kid-friendly": [
        "the new kid in town outshoots everyone",
    ],
    "historical-light": [
        "modern character explains modern values to the past",
    ],
    "pirate": [
        "x marks the spot, treasure is gold",
    ],
    "dragon": [
        "the dragon was a princess all along",
        "dragon defeated by sword to the heart",
    ],
}

# Generic anti-cliches that apply across all genres
GENERIC_ANTI_CLICHES: list[str] = [
    "moral stated explicitly in the closing paragraph",
    "the power of friendship monologue",
    "and then they all laughed",
    "everyone learned a valuable lesson",
    "it turned out to be a dream",
    "the day was saved",
]

"""
Genre taxonomy for the categorizer.

Two-level: each top-level genre has a list of sub-genres. The categorizer
picks one or more (genre, sub-genre) pairs with weights summing to 1.0.
"""

GENRES: dict[str, list[str]] = {
    "adventure": [
        "quest", "treasure-hunt", "survival", "exploration-jungle",
        "exploration-ocean", "exploration-space", "exploration-underground",
        "rescue-mission", "race-against-time", "escape",
    ],
    "fantasy": [
        "high-fantasy", "fairy-tale-classic", "magical-realism",
        "mythology-based", "portal-fantasy", "talking-animals",
        "sword-and-sorcery-lite",
    ],
    "friendship": [
        "unlikely-pair", "new-kid", "friendship-repair", "long-distance",
        "ensemble-crew", "rival-to-friend",
    ],
    "family": [
        "siblings", "grandparent", "blended-family", "new-baby",
        "family-roadtrip", "found-family",
    ],
    "mystery": [
        "whodunit", "detective-sleuth", "missing-object", "hidden-secret",
        "spooky-mystery", "code-and-cipher",
    ],
    "bedtime-calm": [
        "sleepy-creatures", "lullaby-tale", "dreamworld",
        "gentle-nature", "cumulative-comfort",
    ],
    "silly-humor": [
        "absurdist", "wordplay", "gross-out-mild", "mistaken-identity",
        "trickster", "slapstick",
    ],
    "educational": [
        "space-science", "dinosaurs", "weather", "animals",
        "history-vignette", "stem-puzzle", "world-cultures", "math-fable",
    ],
    "fairy-tale-formal": [
        "three-trials", "wish-with-consequences", "transformation",
        "trickster-vs-giant", "riddle-quest",
    ],
    "animal": [
        "realistic-wild", "anthropomorphic", "pet-story",
        "farm-ensemble", "ocean-life",
    ],
    "sci-fi": [
        "space-opera-lite", "time-travel", "robots", "friendly-aliens",
        "future-world", "inventor-kid",
    ],
    "superhero": [
        "origin", "save-the-day", "powers-with-cost",
        "team-up", "everyday-hero",
    ],
    "spooky-mild-horror": [
        "friendly-ghost", "monster-pal", "haunted-but-cozy",
        "halloween-adventure", "urban-legend-flip",
    ],
    "slice-of-life": [
        "first-day-school", "lost-tooth", "birthday",
        "moving-house", "sibling-arrival",
    ],
    "sports-competition": [
        "underdog", "team-chemistry", "personal-best", "weird-sport",
    ],
    "coming-of-age-mini": [
        "new-skill", "first-independence", "conquering-fear",
        "finding-your-thing",
    ],
    "mythology-folk": [
        "world-folktales", "trickster-cycle", "pourquoi-tale",
        "creation-myth-lite",
    ],
    "music-performance": [
        "putting-on-a-show", "stage-fright", "misfit-band", "magic-instrument",
    ],
    "food-adventure": [
        "magical-kitchen", "picky-eater-converts", "bake-off",
        "ingredient-quest",
    ],
    "eco-nature": [
        "save-the-habitat", "animal-helpers", "seasons-cycle", "weather-friend",
    ],
    "heist-kid-friendly": [
        "recover-the-stolen", "prank-heist", "redistribute-justice",
    ],
    "western-kid-friendly": [
        "frontier-friend", "runaway-pony", "ghost-town-mystery",
    ],
    "historical-light": [
        "ancient-civilization", "pirate-age", "viking",
        "samurai", "dustbowl",
    ],
    "pirate": [
        "treasure-island-style", "kid-captain", "sea-monster-friend",
    ],
    "dragon": [
        "dragon-friend", "dragon-misunderstood", "last-dragon", "hatchling",
    ],
}

TONES: list[str] = [
    "whimsical", "epic", "cozy", "zany", "dreamlike", "mysterious",
    "warm", "melancholic-uplifting", "swashbuckling", "mischievous",
    "hushed", "breathless", "wry",
]

# Curated good blends for vague inputs
SAFE_BLEND_DEFAULTS: list[list[dict]] = [
    [{"genre": "adventure", "sub": "quest", "weight": 0.6},
     {"genre": "friendship", "sub": "unlikely-pair", "weight": 0.4}],
    [{"genre": "fantasy", "sub": "talking-animals", "weight": 0.55},
     {"genre": "mystery", "sub": "missing-object", "weight": 0.45}],
    [{"genre": "sci-fi", "sub": "inventor-kid", "weight": 0.6},
     {"genre": "silly-humor", "sub": "absurdist", "weight": 0.4}],
    [{"genre": "bedtime-calm", "sub": "dreamworld", "weight": 0.7},
     {"genre": "fantasy", "sub": "magical-realism", "weight": 0.3}],
    [{"genre": "dragon", "sub": "dragon-friend", "weight": 0.5},
     {"genre": "coming-of-age-mini", "sub": "conquering-fear", "weight": 0.5}],
]

# Hippocratic AI Coding Assignment - Submission

A bedtime-story generator for ages 5-10, built around a multi-agent
"generate -> critique -> revise" loop with a 9-persona judge panel.

---

## How to run

```bash
# 1) Put your OpenAI API key in the .env file (it is gitignored)
#    The .env file already exists; just open it and fill in the value:
#    OPENAI_API_KEY=sk-...

# 2) Install dependencies
pip install -r requirements.txt

# 3) Run the web UI (recommended)
streamlit run app.py

#    or, run the CLI
python main.py
```

### Web UI

`streamlit run app.py` opens a local page with:

- a text box for the story request,
- a **sidebar** to enable/disable individual judges (each shows its
  role tooltip and aggregation weight; the safety judge can be turned
  off but the UI warns you),
- a **live progress bar + status line** that shows which agent is
  running (categorize -> variation -> draft v1 -> judge panel
  N/9 -> verdict -> revise -> ...),
- a **book-page styled output** (parchment background, EB Garamond
  serif, drop cap, justified text) with **download** buttons for
  TXT / Markdown / standalone HTML and a **copy-to-clipboard** button,
- a **score breakdown** expander (per-persona scores, story shape, brief),
- a **post-story feedback** box ("make it funnier", "add a dragon")
  that re-runs the same packet -> storyteller -> verifier -> re-judge
  path used internally.

The model is locked to `gpt-3.5-turbo` per the assignment constraint.

Each run writes its full transcript (brief, variation, every story
draft, every persona's judgement, every revision packet, every verifier
output, the final decision) to `runs/<timestamp>/`. Open that directory
to inspect what each agent did.

---

## What the system does (one paragraph)

Your one-line request is parsed by a **categorizer** into a structured
brief - genre blend with percentages (so "spooky adventure with funny
moments" becomes 55/30/15 across three sub-genres), a soft age lean,
and dials for darkness/humor/stakes (default 0.5/0.4/0.6 - real stakes
are allowed). A **variation engine** then picks one coherent
combination of structural archetype (15 to choose from), 1-2 narrative
spices (30 in the bank), a voice register (10 voices), and 3-5
anti-cliches to forbid this time - which is what makes two identical
requests produce structurally different stories. The **storyteller**
writes the draft against a system prompt that embeds nine
Disney/Pixar/DreamWorks craft principles (off-screen weight,
on-screen aftermath; villains with intent, not gore; comic relief as
pressure-release; etc.) so dark themes are handled the way Aladdin
or Up handle them, with only a hard floor on graphic content. A
**judge panel** of nine personas - including child-5to6, child-9to10,
parent, child-psychologist, marketing-child-delight, and a hard-floor
safety judge - then evaluates the story in parallel, each with `n=3`
self-consistency sampling at low temperature (input tokens billed
once per call, so this is roughly 1.4x cost, not 3x). An **aggregator**
weighs the panel, applies a safety veto if the safety judge fires,
and builds a prioritized **revision packet** that tells the storyteller
what to change *and* what success looks like. The storyteller revises,
returning a self-reported `changes_made` log; a **verifier** then
checks per-issue whether each requested change actually shows up in
the new body and whether named characters / refrain counts / length
were preserved. The loop runs up to 3 iterations, then the user gets
a **post-story feedback turn** ("make it funnier", "add a dragon")
that routes through the same packet -> storyteller -> verifier path.

---

## Block diagram

See [diagram.md](diagram.md) for the full block diagram and design
notes on judge consistency and revision-loop convergence.

---

## Files

```
main.py                # CLI entry, post-story user-feedback loop, reflection
app.py                 # Streamlit web UI (judge selector, progress bar, book-page output, downloads)
pipeline.py            # orchestrator: categorize -> tell -> judge -> revise
llm_client.py          # gpt-3.5-turbo wrapper (n-sampling, parallel, dotenv, JSON mode)
schemas.py             # lightweight dict normalizers / defaulters
agents/
  categorizer.py       # raw text -> structured brief
  variation.py         # picks archetype + spice + voice + anti-cliches
  storyteller.py       # writes / revises the story
  personas.py          # 9 judge personas with anchored rubrics
  judge.py             # parallel panel runner, n=3 self-consistency
  verifier.py          # per-REV resolution check + Python constraint checks
  aggregator.py        # accept / revise / abort + revision packet builder
data/
  genres.py            # 25-genre two-level taxonomy + tones
  archetypes.py        # archetypes, narrative spices, voices, anti-cliche bank
diagram.md             # block diagram + consistency / loop notes
README.md              # you are here
.env                   # OpenAI API key (gitignored)
.env.example           # template
.gitignore             # excludes .env, runs/, __pycache__
requirements.txt       # openai>=1.0, python-dotenv, streamlit>=1.30
runs/                  # per-run transcripts (gitignored)
```

---

## Design highlights

### Categorizer
- 25 top-level genres with sub-genres (adventure, fantasy, mystery,
  spooky-mild-horror, dragon, heist-kid-friendly, ...). See
  `data/genres.py`.
- **Genre blending with weights** that sum to 1.0, capped at 3 genres.
  Adjective+noun phrasing ("spooky adventure") is parsed as
  noun-primary; explicit percentages are honored.
- **Loosened guardrails**: peril, sadness, scary moments, villains who
  do bad things are all allowed. Only graphic gore, sexual content,
  slurs, real-world atrocities, and self-harm/drugs are hard-floor.
  Other inputs are *transformed* (copyrighted character -> inspired-by
  original; real tragedy -> fictional analogue) rather than refused.
- **Three dials** (darkness 0.5, humor 0.4, stakes 0.6 by default)
  that the storyteller modulates against.

### Storyteller
- System prompt embeds the **nine Pixar/Disney/DreamWorks craft
  principles** with one-line examples each (Aladdin, Up, Lion King,
  Toy Story, Inside Out, etc.).
- **Soft age lean, not hard cap.** "Lean toward this band; break it
  when the story is better for it."
- **Variation engine** ensures structural diversity: per generation,
  one archetype + 1-2 spices + voice + anti-cliches are sampled by
  a small LLM call so the choices are *coherent* with the brief
  (not awkward random combos). Two identical requests produce
  structurally different stories.
- **Self-reported `craft_moves_used`** so the verifier can audit
  which principles and spices the model actually deployed.

### Judge panel (9 personas)
1. **child-5to6** - youngest reader's comprehension and scariness
2. **child-9to10** - older reader's "not too babyish" + cleverness
3. **parent-caregiver** - values modeling, read-aloud quality
4. **child-psychologist** - emotional safety, developmental fit
5. **literacy-specialist** - arc clarity, vocab tier, sentence variety
6. **childrens-book-editor** - prose quality, pacing, character voice
7. **marketing-child-delight** - title pull, hook, refrain, reread value
   *(framed as "would a child love this and ask for it again", not
   persuasion to children)*
8. **diversity-representation** - stereotypes, inclusive defaults
9. **safety-content** - HARD FLOOR ONLY (graphic gore, sexual content,
   slurs, real-world atrocities, self-harm/drugs)

Consistency mechanisms (see `agents/judge.py`):
- Anchored 1/3/5 rubric on every criterion.
- Evidence quote required for every score; runner verifies the quote
  actually appears in the body.
- `n=3` self-consistency in a single API call (median per criterion,
  majority vote on blocking flags, union/dedup of actionable feedback).
  This is roughly 1.4x cost vs. one sample, not 3x.
- Strict JSON mode + JSON-only suffix + retry on malformed output.
- All personas in parallel, never seeing each other's outputs (no
  cascade bias).

### Aggregator + revision loop
- Safety veto runs first; if fired, the next iteration revises *only*
  the safety issue with a minimal targeted packet.
- Otherwise: weighted score across personas vs. acceptance threshold,
  plus a per-criterion floor check.
- Revision packet (cap 5 items) includes per-item `success_criterion`
  so the verifier can deterministically check whether each change was
  made.
- Storyteller returns a `changes_made` log mapping each REV-id to a
  before/after quote.
- **Verifier** then checks per-REV resolution AND deterministic Python
  constraints (named characters present, refrain appears 3+ times,
  length within +/- 25% of target). If anything fails, next iteration's
  packet says "you said X but Y still appears" - which makes the loop
  converge rather than ignore feedback.
- Max 3 iterations; if still failing, returns the best draft with a
  transparency note.

### User-feedback turn
After the auto-loop accepts (or aborts), the user can request changes
in plain language. Routed through the same packet -> storyteller ->
verifier -> re-judge path so user feedback is *verified* the same way
auto feedback is.

---

## Original assignment text (for reference)

> # Hippocratic AI Coding Assignment
> Welcome to the [Hippocratic AI](https://www.hippocraticai.com) coding assignment
>
> ## Instructions
> The attached code is a simple python script skeleton. Your goal is to take
> any simple bedtime story request and use prompting to tell a story
> appropriate for ages 5 to 10.
> - Incorporate a LLM judge to improve the quality of the story
> - Provide a block diagram of the system you create that illustrates the flow
>   of the prompts and the interaction between judge, storyteller, user, and
>   any other components you add
> - Do not change the openAI model that is being used.
> - Please use your own openAI key, but do not include it in your final submission.
> - Otherwise, you may change any code you like or add any files

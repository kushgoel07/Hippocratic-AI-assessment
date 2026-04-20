# System Block Diagram

The pipeline that turns a one-line user request into a final story.

```
                          +---------------------+
                          |    USER REQUEST     |
                          | "a story about..."  |
                          +----------+----------+
                                     |
                                     v
                       +-------------+-------------+
                       |        CATEGORIZER        |
                       |  (1 LLM call, n=1)        |
                       |---------------------------|
                       | - 25-genre taxonomy       |
                       | - sub-genre per genre     |
                       | - genre BLEND with        |
                       |   weights (sum=1.0)       |
                       | - darkness/humor/stakes   |
                       |   dials (0..1, def 0.5)   |
                       | - soft age lean (5-6 /    |
                       |   7-8 / 9-10)             |
                       | - loosened guardrails     |
                       |   (transform, not refuse) |
                       +-------------+-------------+
                                     |
                                     v  story BRIEF (JSON)
                       +-------------+-------------+
                       |     VARIATION ENGINE      |
                       |  (1 LLM call, n=1, T=0.9) |
                       |---------------------------|
                       | picks ONE coherent combo: |
                       | - structural archetype    |
                       |   (15 to choose from)     |
                       | - 1-2 narrative spices    |
                       |   (30 in the bank)        |
                       | - voice / register        |
                       |   (10 voices)             |
                       | - 3-5 anti-cliches to     |
                       |   forbid this time        |
                       +-------------+-------------+
                                     |
                                     v  variation choices
                       +-------------+-------------+
                       |        STORYTELLER        |
                       |  (1 LLM call, n=1, T=.85) |
                       |---------------------------|
                       | system prompt embeds the  |
                       | 9 PIXAR/DISNEY/DREAMWORKS |
                       | craft principles +        |
                       | hard floor only           |
                       |---------------------------|
                       | output: title, body,      |
                       | refrain/motif, read-aloud |
                       | notes, craft_moves_used   |
                       | (self-report for audit)   |
                       +-------------+-------------+
                                     |
                                     v  STORY DRAFT
   +---------------------------------+---------------------------------+
   |                       JUDGE PANEL (PARALLEL)                      |
   |       9 personas x n=3 self-consistency samples per persona       |
   |   (input billed once per call when n>1 -> cheaper than 3 calls)   |
   |-------------------------------------------------------------------|
   |  child-5to6      |  child-9to10     |  parent-caregiver           |
   |  child-psych     |  literacy-spec   |  childrens-book-editor      |
   |  marketing-      |  diversity-      |  safety-content             |
   |  child-delight   |  representation  |  (HARD FLOOR ONLY)          |
   |-------------------------------------------------------------------|
   | each persona:                                                     |
   | - anchored rubric (1/3/5 with explicit anchors)                   |
   | - evidence_quote required for every score                         |
   | - n=3 samples -> median per criterion, majority blocking flag,    |
   |   union of actionable feedback (deduped)                          |
   | - evidence-quote validity check (substring/near-match in body)    |
   +---------------------------------+---------------------------------+
                                     |
                                     v  per-persona judgements
                       +-------------+-------------+
                       |        AGGREGATOR         |
                       |  (pure Python, no LLM)    |
                       |---------------------------|
                       | - safety veto check       |
                       | - weighted score across   |
                       |   personas vs threshold   |
                       | - criterion floor check   |
                       | - priority-ordered packet |
                       |   (cap 5 items)           |
                       +-+-----------+-----------+-+
                         |           |           |
               accept    |    revise |     abort | (max iters)
                         |           v           |
                         |  +--------+--------+  |
                         |  | REVISION PACKET |  |
                         |  | REV-1..REV-5    |  |
                         |  | each has:       |  |
                         |  |  - issue        |  |
                         |  |  - evidence     |  |
                         |  |  - required     |  |
                         |  |    change       |  |
                         |  |  - success      |  |
                         |  |    criterion    |  |
                         |  +--------+--------+  |
                         |           |           |
                         |           v           |
                         |  +--------+--------+  |
                         |  |   STORYTELLER   |  |
                         |  |   (revision)    |  |
                         |  | + change_log    |  |
                         |  +--------+--------+  |
                         |           |           |
                         |           v           |
                         |  +--------+--------+  |
                         |  |    VERIFIER     |  |
                         |  | per-REV "did    |  |
                         |  |  you actually   |  |
                         |  |  change it?"    |  |
                         |  | + Python        |  |
                         |  |  constraint     |  |
                         |  |  checks         |  |
                         |  |  (chars, len,   |  |
                         |  |   refrain ct)   |  |
                         |  +--------+--------+  |
                         |           |           |
                         |           v re-judge  |
                         |       (loop, max 3    |
                         |        iterations)    |
                         |                       |
                         v                       v
                       +-+-----------------------+-+
                       |      FINAL STORY +        |
                       |   per-iter scores +       |
                       |   transcript dump to      |
                       |   runs/<timestamp>/       |
                       +------------+--------------+
                                    |
                                    v
                       +------------+--------------+
                       |    USER FEEDBACK TURN     |
                       | "make it funnier" etc.    |
                       | -> packet REV-U1          |
                       | -> storyteller            |
                       | -> verifier               |
                       | -> re-judge (final pass)  |
                       | -> updated story          |
                       +---------------------------+
```

## How the judge "stays consistent"

- **Anchored rubric**: every criterion has explicit 1 / 3 / 5 anchors
  baked into the prompt. The model isn't picking a "good/bad" vibe; it's
  picking which anchor sentence the story matches.
- **Evidence requirement**: every score must cite a verbatim quote from
  the story. The runner then verifies the quote actually exists in the
  body (substring or 6-word-window match). Hallucinated criticism gets
  caught.
- **n=3 self-consistency, cheaply**: each persona is asked once with
  `n=3`. Input tokens are billed only once per request, so this costs
  about 1.4x a single call - not 3x. We then take the median per
  criterion, majority-vote on blocking flags, and union/dedup the
  actionable feedback.
- **Strict JSON output**: `response_format=json_object` plus a JSON-only
  system suffix. Bad JSON triggers an automatic retry.
- **Order-independence**: judges run in parallel and never see each
  other's outputs. No cascade bias.
- **Weighted aggregation**: each persona has an explicit weight; the
  safety judge can veto regardless of weighted score.

## How the revision loop "actually implements" the feedback

- The aggregator builds a structured packet: `{id, issue, evidence,
  required_change, success_criterion}` per item, capped at 5.
- The storyteller is required to return a `changes_made` array
  (REV-id -> what_i_did, before_quote, after_quote).
- The verifier then independently checks (per REV-id) whether the
  success_criterion is satisfied in the revised body, plus deterministic
  Python checks for character presence, refrain count, and length range.
- If the verifier fails any item, the next iteration's packet says
  "you said X but the body still contains Y" - so the loop converges
  rather than ignoring feedback.
```

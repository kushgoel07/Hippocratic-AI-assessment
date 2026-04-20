# Block Diagram

## High-level pipeline

```
                            ┌──────────────────────────┐
   user request ──────────► │   app.py (Streamlit UI)  │
   age range / level        │  - request box           │
   judge picker             │  - judge people-cards    │
                            │  - progress + book view  │
                            └────────────┬─────────────┘
                                         │ generate_story(...)
                                         ▼
                  ┌───────────────────────────────────────────┐
                  │            pipeline.py                    │
                  │   orchestrator + run_dir transcript       │
                  └───────────────────────────────────────────┘
                                         │
       ┌─────────────────┬───────────────┼─────────────────┬──────────────┐
       ▼                 ▼               ▼                 ▼              ▼
 ┌───────────┐    ┌───────────┐   ┌────────────┐   ┌────────────┐  ┌────────────┐
 │ categorizer│   │ variation │   │ storyteller│   │   judge    │  │ aggregator │
 │  agent     │   │  engine   │   │  (write/   │   │  panel     │  │ + verifier │
 │            │   │           │   │   revise)  │   │ (10 perso- │  │            │
 │  brief     │──►│ archetype │──►│ draft v_n  │──►│  nas, par- │─►│ accept /   │
 │  + dials   │   │ + voice + │   │            │   │  allel,    │  │ revise /   │
 │  + age/    │   │ spices +  │   │            │   │  adaptive  │  │ abort      │
 │  reading   │   │ anti-     │   │            │   │  n_samples)│  │            │
 │  prefs     │   │ cliches   │   │            │   │            │  │            │
 └─────┬─────┘    └─────┬─────┘   └─────┬──────┘   └─────┬──────┘  └─────┬──────┘
       │                │               ▲                │               │
       │                │               │ revision       │ scores +      │
       │                │               │ packet         │ evidence      │
       │                │               └────────────────┴───────────────┤
       │                │                                                │
       │                │                       ┌────────────────────────┘
       │                │                       │  if revise:
       │                │                       ▼
       │                │              ┌────────────────┐
       │                │              │  verifier      │  (runs in
       │                │              │  (REV-X        │   background
       │                │              │   resolution + │   in parallel
       │                │              │   constraints) │   with next
       │                │              └────────────────┘   judge round)
       │                │
       ▼                ▼
 ┌────────────────────────────┐         shared infrastructure
 │ data/genres.py             │ ◄────────────────────────┐
 │ data/archetypes.py         │                          │
 │ agents/personas.py         │                          │
 │ schemas.py (normalize_*)   │                          │
 │ llm_client.py (call_json)  │ ◄─── all agents call ────┤
 └────────────────────────────┘                          │
                                                         │
 runs/<timestamp>/   ◄─── transcript persisted by pipeline.py
   01_brief.json
   02_variation.json
   03_story_v1.json
   04_panel_v{n}.json
   05_decision_v{n}.json
   06_story_v{n+1}.json
   07_verifier_v{n+1}.json
   08_final.json
```

## Iteration loop (steps 4–6)

```
        ┌───────── draft v_n ─────────┐
        │                             │
        ▼                             │
   ┌─────────┐    panel    ┌──────────┴─────┐
   │  judge  │────────────►│   aggregator   │
   │  panel  │             │                │
   └─────────┘             └──┬──────┬──────┘
                              │      │
              accept ◄────────┘      └────────► revise
              (exit)                            │
                                                ▼
                                      ┌───────────────────┐
                                      │  storyteller      │
                                      │  revise_story()   │
                                      └─────────┬─────────┘
                                                │ draft v_{n+1}
                                ┌───────────────┴─────────────────┐
                                │                                 │
                                ▼ (parallel)                      ▼
                       ┌────────────────┐               ┌──────────────────┐
                       │  verifier      │               │  judge panel     │
                       │  (background)  │               │  on v_{n+1}      │
                       └────────────────┘               └──────────────────┘
                                │                                 │
                                └──────► joined at top of next ◄──┘
                                         iteration; verifier
                                         result attached to
                                         iter_record, then
                                         decide() runs
```

## Per-judge panel (inside `agents/judge.py`)

```
                        story + brief
                              │
                              ▼
              ┌───────────────────────────────┐
              │   ThreadPoolExecutor          │
              │   one task per enabled        │
              │   persona × n_samples         │
              └───────────────┬───────────────┘
                              │
   ┌───────┬────────┬─────────┼──────────┬─────────┬────────┬────────┐
   ▼       ▼        ▼         ▼          ▼         ▼        ▼        ▼
 child   child    parent    psych     literacy   editor   marketing  diversity
 5–6     9–10     -giver
   │       │        │         │          │         │        │        │
   └───────┴────────┴────┬────┴──────────┴─────────┴────────┴────────┘
                         │           safety-content (n=3)
                         │           narrative-tension (n=3)
                         │
                         ▼
              aggregate per persona:
              majority verdict, score
              median, evidence merge
                         │
                         ▼
                    panel JSON
```

## Data shapes (key contracts)

```
brief                  variation                 story (draft)
─────                  ─────────                 ─────────────
genre_blend[]          structural_archetype      title
tone_blend[]           narrative_spices[]        body
characters[]           voice                     refrain_or_motif
setting_hints[]        anti_cliches[]            craft_moves_used[]
themes[]               rationale                 conflict_engine{
explicit_constraints[]                             want, opposition,
soft_age_lean                                      stakes, setback,
age_range{min,max}     panel                      false_summit,
reading_level          ─────                      recognition,
length_target_words    persona_results[]:         cost_paid
darkness/humor/         scores{...}               }
  stakes dials          flags[]                  read_aloud_notes
safety_flags[]          evidence_quotes[]
transformations[]       verdict
                       overall_score
```

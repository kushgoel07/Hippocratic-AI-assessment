# Block Diagram

## High-level pipeline (Mermaid — renders on GitHub)

```mermaid
flowchart TD
    User([User request<br/>+ age range<br/>+ reading level<br/>+ judge picks])
    UI["app.py<br/>Streamlit UI"]
    Pipe["pipeline.py<br/>orchestrator"]

    Cat["categorizer<br/>brief + dials"]
    Var["variation<br/>archetype + voice<br/>+ spices + anti-cliches"]
    ST["storyteller<br/>write / revise"]
    Judge["judge panel<br/>10 personas, parallel<br/>adaptive n_samples"]
    Agg["aggregator<br/>accept / revise / abort"]
    Ver["verifier<br/>(background, parallel<br/>with next judge round)"]

    LLM[("llm_client.py<br/>call_json")]
    Schemas[("schemas.py<br/>normalize_*")]
    Data[("data/genres<br/>data/archetypes<br/>agents/personas")]
    Runs[("runs/&lt;timestamp&gt;/<br/>full transcript JSON")]

    User --> UI
    UI -->|generate_story| Pipe
    Pipe --> Cat --> Var --> ST --> Judge --> Agg
    Agg -- accept --> Final([final story])
    Agg -- revise --> ST
    ST -. revised draft .-> Ver
    Ver -. result joined<br/>at next iter .-> Pipe

    Cat -.uses.-> LLM
    Var -.uses.-> LLM
    ST -.uses.-> LLM
    Judge -.uses.-> LLM
    Ver -.uses.-> LLM
    Cat -.-> Schemas
    Var -.-> Schemas
    ST -.-> Schemas
    Cat -.-> Data
    Var -.-> Data
    Judge -.-> Data

    Pipe -. writes each step .-> Runs

    classDef agent fill:#fff5e0,stroke:#7a52c1,stroke-width:2px,color:#2c1810;
    classDef infra fill:#e7defc,stroke:#7a52c1,stroke-width:1px,color:#2c1810;
    classDef io fill:#d6f5d6,stroke:#2c8a2c,stroke-width:1px,color:#1a3d1a;
    class Cat,Var,ST,Judge,Agg,Ver agent;
    class LLM,Schemas,Data,Runs infra;
    class User,UI,Final,Pipe io;
```

## Iteration loop

```mermaid
flowchart LR
    Draft([draft v_n]) --> J["judge panel"]
    J --> A["aggregator"]
    A -- accept --> Done([exit / final])
    A -- abort --> Done
    A -- revise --> R["storyteller<br/>revise_story"]
    R --> NewDraft([draft v_n+1])
    NewDraft --> J2["judge panel<br/>(next iter)"]
    NewDraft -. parallel .-> V["verifier<br/>(background)"]
    V -. attached at .-> J2

    classDef agent fill:#fff5e0,stroke:#7a52c1,stroke-width:2px,color:#2c1810;
    class J,A,R,J2,V agent;
```

## Judge panel internals

```mermaid
flowchart TD
    Input([story + brief])
    Pool["ThreadPoolExecutor<br/>persona × n_samples tasks"]
    Input --> Pool

    P1["child-5to6<br/>n=2"]
    P2["child-9to10<br/>n=1"]
    P3["parent-caregiver<br/>n=1"]
    P4["child-psychologist<br/>n=2"]
    P5["literacy-specialist<br/>n=1"]
    P6["childrens-book-editor<br/>n=1"]
    P7["marketing-child-delight<br/>n=1"]
    P8["diversity-representation<br/>n=1"]
    P9["narrative-tension<br/>n=3 (critical)"]
    P10["safety-content<br/>n=3 (critical)"]

    Pool --> P1 & P2 & P3 & P4 & P5 & P6 & P7 & P8 & P9 & P10
    P1 & P2 & P3 & P4 & P5 & P6 & P7 & P8 & P9 & P10 --> Aggregate["per-persona aggregate<br/>majority verdict<br/>median scores<br/>merged evidence"]
    Aggregate --> Out([panel JSON])

    classDef critical fill:#ffe0e0,stroke:#c1525a,stroke-width:2px,color:#2c1810;
    class P9,P10 critical;
```

---

## ASCII fallback (for editors that don't render Mermaid)

### High-level pipeline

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

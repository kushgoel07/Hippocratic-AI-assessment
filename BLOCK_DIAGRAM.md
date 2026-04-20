# Block Diagram

## High-level pipeline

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

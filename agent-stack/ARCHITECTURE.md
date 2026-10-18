# agent-stack — Architecture

A local-first agentic coding stack for an 8 GB GPU: **Aider** drives an edit→test loop over your
repo, a **local model (Ornith)** plans and writes the code, **nomic-embed** provides semantic
retrieval, and a one-flag switch escalates *planning* to a **frontier model (Claude)** for
large-codebase, long-horizon work. All components verified end-to-end 2026-10-18.

---

## 1. System

```mermaid
flowchart TB
    U["Developer<br/>task prompt"]

    subgraph AGENT["Agent layer — Aider"]
        AL["aider-local.sh"]
        RM["repo-map<br/>(tree-sitter: whole-repo symbol map)"]
        LOOP["edit → pytest → fix loop"]
    end

    subgraph RETR["Retrieval layer"]
        SE["search.py<br/>semantic top-k files"]
        IDX["index.py<br/>char-budget chunks + embed"]
        DB[("code_index.db<br/>752 chunks · 768-dim")]
    end

    subgraph SERVE["Local serving — 8 GB GPU (~7.9 GB, co-resident)"]
        ORN["Ornith-1.5-35B-A3B<br/>:8080 · DFlash · ~5 GB"]
        EMB["nomic-embed v1.5<br/>:8082 · ~0.1 GB"]
    end

    subgraph CLOUD["Frontier — optional (--planner)"]
        CL["Claude<br/>architect / planner"]
    end

    REPO[("Your repo<br/>*.py *.md *.sh ...")]

    U --> AL
    AL --> SE
    REPO --> IDX
    IDX -->|writes| DB
    SE -->|reads| DB
    IDX -. "embed docs" .-> EMB
    SE -. "embed query" .-> EMB
    AL --> RM
    RM -->|scans| REPO
    AL --> LOOP
    LOOP -->|"plan + edit"| ORN
    LOOP -. "--planner: plan only" .-> CL
    CL -. "diffs applied by" .-> ORN
    LOOP -->|"apply edits"| REPO
    LOOP -->|"run tests"| REPO
```

**Flow:** your task → `search.py` finds the relevant files (via nomic-embed vectors in
`code_index.db`) → Aider seeds them + builds a repo-map of *every* symbol in the repo → the model
proposes an edit → Aider applies it and runs `pytest` → failures loop back for a fix.

---

## 2. The edit→test loop (one task)

```mermaid
sequenceDiagram
    actor Dev
    participant Aider
    participant Search as search.py
    participant Embed as nomic-embed :8082
    participant Model as Ornith :8080
    participant Repo
    participant Tests as pytest

    Dev->>Aider: task prompt
    Aider->>Search: --files "task"
    Search->>Embed: embed query (search_query:)
    Embed-->>Search: 768-dim vector
    Search-->>Aider: top-6 relevant files
    Aider->>Repo: build repo-map (all symbols)
    Aider->>Model: repo-map + seeded files + task
    Model-->>Aider: edit (diff)
    Aider->>Repo: apply edit
    Aider->>Tests: pytest -q
    Tests-->>Aider: pass / fail
    loop while failing
        Aider->>Model: failures + context
        Model-->>Aider: fix
        Aider->>Repo: apply fix
        Aider->>Tests: pytest -q
    end
    Aider-->>Dev: done + git diff
```

The repo-map is what beats the context wall: the model sees a *compressed signature map of the
whole repo* (not the bodies) every turn, so it is structurally aware of 20k LOC while only the
handful of seeded files are loaded in full.

---

## 3. Mode routing — local vs. frontier escalation

```mermaid
flowchart LR
    T["task"] --> Q{"--planner ?"}
    Q -->|"no (default)"| L["LOCAL<br/>no cloud"]
    Q -->|"yes"| P["PLANNER<br/>architect/editor split"]

    L --> ORN1["Ornith :8080<br/>plans AND edits"]

    P --> CLA["Claude<br/>architect: plans the change"]
    CLA --> ORN2["Ornith :8080<br/>editor: writes the diffs"]

    classDef cloud fill:#fde,stroke:#c49;
    classDef local fill:#def,stroke:#49c;
    class CLA cloud;
    class ORN1,ORN2 local;
```

`--planner` uses Aider's native **architect/editor** split: Claude does the hard long-horizon
reasoning (where local models lose coherence at scale), local Ornith applies the mechanical
edits — so cloud tokens are spent on *thinking*, not *typing*. Needs `ANTHROPIC_API_KEY`;
override the architect with `PLANNER_MODEL` (default `sonnet`).

---

## 4. Where it holds, and where it hands off

```mermaid
flowchart LR
    S1["~130 LOC<br/>(one function/class)"]:::ok
    S2["~20k LOC<br/>(a project)"]:::ok
    S3["~200k LOC<br/>(a system)"]:::warn
    S4["~2M LOC<br/>(kernel-scale)"]:::bad

    S1 --> S2 --> S3 --> S4

    S1 -.-> M1["LOCAL: trivial"]
    S2 -.-> M2["LOCAL: repo-map + retrieval<br/>Ornith/MiMo — ships"]
    S3 -.-> M3["--planner: Claude plans,<br/>local grinds + retrieval"]
    S4 -.-> M4["process problem:<br/>agent over subsystems only"]

    classDef ok fill:#dfd,stroke:#4a4;
    classDef warn fill:#ffd,stroke:#aa4;
    classDef bad fill:#fdd,stroke:#a44;
```

Context is the hard wall: code ≈ 10 tokens/line, so Ornith's 128k window ≈ ~12k LOC in view at
once. Past that, the job stops being *generation* and becomes *decompose → retrieve → edit →
test* — which is why retrieval + repo-map + the frontier-planner escalation are the architecture,
not raw model size.

---

## 5. Components

| Component | File | Port | Role |
|---|---|---|---|
| Chat / coder | `serve-ornith.sh` → Ornith-1.5-35B-A3B | 8080 | plan + edit (DFlash, `--reasoning-budget 2000`) |
| Embeddings | `serve-embed.sh` → nomic-embed v1.5 | 8082 | `/v1/embeddings` (`--parallel 1 -ub 8192`) |
| Indexer | `index.py` | — | repo → ~1500-char chunks → `code_index.db` |
| Search | `search.py` | — | query → top-k files (`--files` feeds `aider`) |
| Agent | `aider-local.sh` | — | repo-map + `pytest` loop; `--planner` escalates |
| Store | `code_index.db` | — | SQLite: path, line-range, text, 768-dim embedding |

**Model roles:** Ornith = default planner+coder · MiMo-9B (`--reasoning-budget 8000`) = faster
bulk edits · Bonsai-2-4B = cheap fixes · Claude (`--planner`) = long-horizon planning.
See `../DEPLOYMENT.md` for the full model catalog and the bounded-thinking rule.

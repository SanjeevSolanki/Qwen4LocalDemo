# agent-stack — Architecture

A local-first agentic coding stack for a single **8 GB GPU** (RTX A4000 Laptop, Ampere sm_86) +
64 GB RAM on Windows. **Aider** runs an edit→test loop over your repo; a local model (**Ornith**)
plans and writes code; **nomic-embed** powers semantic retrieval; and a one-flag switch escalates
*planning* to a frontier model (**Claude**) for long-horizon, large-codebase work. Everything here
was verified end-to-end on 2026-10-18 (Aider generated and applied a real edit via local Ornith;
retrieval returned correct files; both servers co-resident at 7.9 GB).

## Contents
1. [System context](#1-system-context)
2. [Deployment topology](#2-deployment-topology)
3. [Components (responsibilities, I/O, config, failure modes)](#3-components)
4. [Data model](#4-data-model)
5. [Indexing pipeline](#5-indexing-pipeline)
6. [Retrieval & ranking](#6-retrieval--ranking)
7. [The edit→test loop](#7-the-edittest-loop)
8. [Frontier escalation (architect/editor split)](#8-frontier-escalation)
9. [Interface contracts (HTTP)](#9-interface-contracts)
10. [Resource budget & performance](#10-resource-budget--performance)
11. [Design decisions & rationale](#11-design-decisions--rationale)
12. [Configuration reference](#12-configuration-reference)
13. [Operations & troubleshooting](#13-operations--troubleshooting)
14. [Scaling & extension](#14-scaling--extension)

---

## 1. System context

```mermaid
flowchart TB
    U["Developer<br/>task prompt"]

    subgraph AGENT["Agent layer — Aider (client process)"]
        AL["aider-local.sh<br/>entrypoint + mode select"]
        RM["repo-map<br/>(tree-sitter: ranked whole-repo symbol map)"]
        LOOP["edit → apply → pytest → fix loop"]
    end

    subgraph RETR["Retrieval layer (Python, no GPU)"]
        SE["search.py<br/>query → cosine → top-k files"]
        IDX["index.py<br/>walk → chunk → embed → store"]
        DB[("code_index.db<br/>SQLite · 752 chunks · 768-dim")]
    end

    subgraph SERVE["Local serving — 8 GB GPU (~7.9 GB co-resident)"]
        ORN["llama-server: Ornith-1.5-35B-A3B<br/>:8080 /v1/chat/completions · DFlash"]
        EMB["llama-server: nomic-embed v1.5<br/>:8082 /v1/embeddings"]
    end

    subgraph CLOUD["Frontier — optional (--planner)"]
        CL["Claude (Anthropic API)<br/>architect / planner"]
    end

    REPO[("Working repo<br/>*.py *.md *.sh ...")]

    U --> AL
    AL --> SE
    REPO --> IDX
    IDX -->|writes rows| DB
    SE -->|reads rows| DB
    IDX -. "POST /v1/embeddings (docs)" .-> EMB
    SE -. "POST /v1/embeddings (query)" .-> EMB
    AL --> RM
    RM -->|scans| REPO
    AL --> LOOP
    LOOP -->|"POST /v1/chat/completions"| ORN
    LOOP -. "--planner: plan only" .-> CL
    CL -. "diffs applied by" .-> ORN
    LOOP -->|"apply edits"| REPO
    LOOP -->|"pytest -q"| REPO
```

Three tiers: a **client** (Aider + the two Python CLIs), a **GPU serving** tier (two
`llama-server` processes), and an **optional cloud** tier reached only with `--planner`. The only
state is the git repo and `code_index.db`.

---

## 2. Deployment topology

All processes run on one host; the two model servers share the single GPU.

```mermaid
flowchart LR
    subgraph HOST["Windows host — 1 GPU, 64 GB RAM"]
        direction TB
        subgraph GPU["RTX A4000 Laptop — 8 GB VRAM"]
            direction TB
            O["Ornith weights (offloaded MoE)<br/>+ DFlash draft + KV ≈ 5.0 GB"]
            N["nomic-embed ≈ 0.1 GB"]
            FREE["headroom ≈ 2.8 GB"]
        end
        P1["proc: llama-server.exe (turboquant)<br/>127.0.0.1:8080"]
        P2["proc: llama-server.exe (turboquant)<br/>127.0.0.1:8082"]
        P3["proc: python (aider / index / search)"]
    end
    P1 --- O
    P2 --- N
    P3 -->|HTTP localhost| P1
    P3 -->|HTTP localhost| P2
```

- Both servers are the **turboquant** `llama-server.exe`; they bind loopback only (`127.0.0.1`).
- MoE expert weights for Ornith live in **system RAM** (`-ncmoe 32`); only active experts + KV +
  the DFlash draft sit in VRAM, which is why a 35B model fits in ~5 GB.
- nomic-embed is fully GPU-resident (`-ngl 99`), tiny.
- `LLAMA_ARG_*` env vars are cleared before launch in both serve scripts (turbo3 env leak would
  otherwise crash startup).

---

## 3. Components

| Component | Process | Responsibility | Inputs → Outputs | Key failure modes |
|---|---|---|---|---|
| `serve-ornith.sh` | llama-server :8080 | planner + coder | chat messages → completion | OOM if `-ncmoe` too low; empty `content` if `max_tokens` < thinking budget |
| `serve-embed.sh` | llama-server :8082 | text embeddings | strings → 768-d vectors | **500** if a chunk > ubatch or > slot ctx (see §13) |
| `index.py` | python | build the vector store | repo files → `code_index.db` | HTTP 500 on oversized chunks; silently skips files > 150 KB |
| `search.py` | python | rank files by relevance | query → top-k `path:line` | empty output if embed server down or DB missing |
| `aider-local.sh` | python (aider) | the agentic loop | task → applied git edits | needs both servers; `--planner` needs `ANTHROPIC_API_KEY` |
| `code_index.db` | SQLite file | persisted embeddings | — | stale after large edits → re-run `index.py` |

**Model-role assignment** (see `../DEPLOYMENT.md` for the full catalog + the bounded-thinking rule):

| Role | Model | Why |
|---|---|---|
| Default planner + coder | **Ornith-35B-A3B** | best all-round reasoning+coding, 128k ctx, DFlash speed |
| Fast bulk edits | **MiMo-9B** (`--reasoning-budget 8000`) | 47 t/s, 23/28 greenfield, all-GPU |
| Cheap mechanical fixes | **Bonsai-2-4B** | 21/21 bug-fix at 2.6 GB |
| Long-horizon planning | **Claude** (`--planner`) | coherence across 50+ steps local models lack |

---

## 4. Data model

`code_index.db` is a single SQLite table — one row per text chunk.

```mermaid
erDiagram
    CHUNKS {
        TEXT path "repo-relative file path"
        INT  s    "start line (1-based)"
        INT  e    "end line (inclusive)"
        TEXT text "the chunk source (<= 1800 chars)"
        BLOB emb  "768 x float32, little-endian (struct '768f')"
    }
```

- **Grain:** a chunk is a contiguous line span capped at ~1500 chars (hard-capped 1800), with a
  10-line overlap between adjacent chunks so a symbol spanning a boundary is still retrievable.
- **Embedding:** 768-dim float32, stored as a packed binary blob (`struct.pack("768f", ...)`);
  decoded at query time. No ANN index — brute-force cosine over all rows (fine at < ~10k chunks).
- **Identity:** `(path, s, e)` is effectively the key; the table is dropped and rebuilt each
  `index.py` run (no incremental update yet — see §14).

---

## 5. Indexing pipeline

```mermaid
sequenceDiagram
    participant I as index.py
    participant FS as filesystem
    participant E as nomic-embed :8082
    participant DB as code_index.db

    I->>FS: os.walk(root), prune SKIP dirs
    loop each file (ext in EXTS, size <= 150 KB)
        I->>FS: read lines
        I->>I: chunk by char budget (~1500, cap 1800), 10-line overlap
        I->>I: prefix each chunk "search_document: "
        Note over I: batch of 8 chunks
        I->>E: POST /v1/embeddings {input:[8 docs]}
        E-->>I: 8 x 768-d vectors
        I->>DB: INSERT (path, s, e, text, packed emb)
    end
    I->>DB: COMMIT
    Note over I,DB: this repo: 77 files → 752 chunks in ~10 s
```

**Skipped by design:** `.git`, `.venv`, `__pycache__`, `node_modules`, `marker-out*`, `pdfs*`,
`data`, `outputs`, `agent-stack`; and `.json` (bench outputs are huge/noisy) and any file > 150 KB.
**Indexed extensions:** `.py .md .sh .js .ts .toml`.

---

## 6. Retrieval & ranking

```mermaid
flowchart LR
    Q["query string"] --> P["prefix 'search_query: '"]
    P --> EV["embed → 768-d q"]
    EV --> SC["cosine(q, emb) for every row"]
    SC --> SORT["sort desc"]
    SORT --> MODE{"--files ?"}
    MODE -->|no| HITS["top-k: score  path:lines  snippet"]
    MODE -->|yes| FILES["unique top-k paths<br/>(space-joined → aider /add)"]
```

- **Asymmetric prefixes** are required by nomic-embed v1.5: documents use `search_document: `,
  queries use `search_query: `. Mismatching them measurably degrades recall.
- **Cosine** is computed in pure Python (`sum(x*y)/(|a||b|)`); at 752 chunks a query is < 1 s.
- `--files` mode dedupes to unique file paths so the output drops straight into `aider`’s context
  (`aider-local.sh` calls `search.py --files "$TASK" 6`).

Verified queries (top hit): *"spreadsheet formula evaluator with cycle detection"* →
`spreadsheet_bench.py` (0.732); *"self-debug loop that regenerates failing code"* →
`bench_selfdebug.py`.

---

## 7. The edit→test loop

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
    Aider->>Search: --files "task" 6
    Search->>Embed: embed query
    Embed-->>Search: vector
    Search-->>Aider: top-6 files
    Aider->>Repo: build repo-map (ranked symbols, --map-tokens 8192)
    Aider->>Model: repo-map + seeded files + task
    Model-->>Aider: edit (search/replace diff)
    Aider->>Repo: apply edit
    Aider->>Tests: pytest -q
    Tests-->>Aider: pass / fail
    loop while failing
        Aider->>Model: failing output + context
        Model-->>Aider: fix diff
        Aider->>Repo: apply fix
        Aider->>Tests: pytest -q
    end
    Aider-->>Dev: summary + git diff
```

The **repo-map** is what beats the context wall: Aider sends a *ranked signature map of the whole
repo* (names/signatures, not bodies) every turn, so the model is structurally aware of ~20k LOC
while only the ~6 seeded files are loaded in full — all inside Ornith’s 128k window.

---

## 8. Frontier escalation

```mermaid
flowchart LR
    T["task"] --> Q{"--planner ?"}
    Q -->|"no (default)"| L["LOCAL: no cloud"]
    Q -->|"yes"| P["PLANNER: architect/editor split"]

    L --> ORN1["Ornith :8080<br/>plans AND edits"]
    P --> CLA["Claude<br/>architect: designs the change"]
    CLA --> ORN2["Ornith :8080<br/>editor: writes the diffs"]

    classDef cloud fill:#fde,stroke:#c49;
    classDef local fill:#def,stroke:#49c;
    class CLA cloud
    class ORN1,ORN2 local
```

`--planner` maps to aider’s native `--architect --model <planner> --editor-model openai/ornith`.
Claude produces a natural-language plan; local Ornith turns it into concrete search/replace edits.
Cloud tokens are spent on *judgment*, not *typing* — the fix for the long-horizon coherence local
models lose at 200k-LOC scale. Needs `ANTHROPIC_API_KEY`; `PLANNER_MODEL` overrides the architect
(default `sonnet`). Without the flag, zero bytes leave the machine.

---

## 9. Interface contracts (HTTP)

Both servers speak the OpenAI wire format over loopback.

**Embeddings** — `POST http://127.0.0.1:8082/v1/embeddings`
```json
// request
{ "model": "nomic-embed", "input": ["search_document: <text>", "..."] }
// response
{ "data": [ { "embedding": [/* 768 floats */] }, ... ] }
```

**Chat** — `POST http://127.0.0.1:8080/v1/chat/completions`
```json
// request
{ "model": "ornith", "messages": [...], "max_tokens": N, "temperature": 0.2 }
// response
{ "choices": [ { "message": {"content": "..."}, "finish_reason": "stop" } ],
  "timings": { "predicted_per_second": 38.0, "prompt_per_second": 460.0 } }
```
Notes: Ornith is a thinking model — if `max_tokens` is smaller than the reasoning budget, `content`
comes back empty (the budget ate the output). `timings` is turboquant-specific and is how the
benches read decode/prefill t/s.

---

## 10. Resource budget & performance

**VRAM (8 GB total), both servers co-resident — measured:**
| Item | VRAM |
|---|---|
| Ornith Q4_K_M, `-ncmoe 32`, DFlash draft, KV @ 128k | ~5.0 GB |
| nomic-embed (`-ngl 99`) | ~0.1 GB |
| Working/compute buffers | ~2.7 GB |
| **Total** | **~7.9 GB** (fits, ~0.3 GB spare) |

**Context budget (Ornith 128k window), typical task:**
| Consumer | Tokens |
|---|---|
| repo-map (`--map-tokens 8192`) | ~8k |
| 6 seeded files | ~10–30k |
| conversation + plan + diffs | ~5–20k |
| **Headroom to 131,072** | large |

**Token ↔ LOC rule of thumb:** code ≈ **10 tokens/line** → 128k ctx ≈ **~12k LOC** visible at once.

**Measured latencies (this box):** index 77 files → 752 chunks in **~10 s**; semantic query **< 1 s**;
chat sanity **~2 s**; a one-file aider edit **seconds** (690 sent / 174 received tokens). Ornith
decode ~38 t/s (DFlash), prefill ~460 t/s.

---

## 11. Design decisions & rationale

| Decision | Why | Alternative rejected |
|---|---|---|
| **Char-budget chunking (~1500)** | nomic-embed’s native context is **2048 tokens**; bigger chunks rope-scale and lose quality (and 500 the server) | fixed 80-line chunks → one blew to 13k tokens |
| **`--parallel 1` on embed server** | default splits `-c` into 4 slots (~2048 ea); a long chunk overflows a slot → 500 | leaving default parallelism |
| **Brute-force cosine (no ANN)** | < 10k chunks, query < 1 s, zero deps | FAISS/hnswlib — needless complexity at this scale |
| **Repo-map as primary context** | structural awareness of the *whole* repo without loading it; beats the context wall | dumping files into context — overflows fast |
| **Semantic seed + repo-map together** | repo-map gives structure, embeddings give "code *about* X" when names don’t match | either alone misses cases |
| **DFlash + `--reasoning-budget 2000`** | snappy interactive edits; bounded thinking avoids truncation (see memory) | unbounded thinking → slow + truncates |
| **Architect/editor split for `--planner`** | pay frontier rates for planning only; local does the volume | all-cloud (cost) or all-local (weak at scale) |
| **MoE offload (`-ncmoe 32`)** | fits a 35B in ~5 GB so embed co-resides | dense 35B wouldn’t fit at all |

---

## 12. Configuration reference

**`serve-ornith.sh`** — `-ncmoe 32` (MoE experts to CPU), `-c 131072` (128k ctx), `-md <draft>
--spec-type draft-dflash --kv-unified` (DFlash spec decoding), `--cache-type-v turbo3`,
`--reasoning-budget 2000` (snappy), `--alias ornith`, `--port 8080`.

**`serve-embed.sh`** — `--embedding --pooling mean`, `-c 8192 -b 8192 -ub 8192 --parallel 1`
(single slot big enough for any chunk), `--alias nomic-embed`, `--port 8082`.

**`index.py`** — `EXTS`, `SKIP`, `MAXFILE=150_000`, `CHARS=1500`, `OVERLAP_LN=10`, client batch 8.

**`aider-local.sh`** — `--map-tokens 8192`, `--auto-test --test-cmd "pytest -q"`,
`--model openai/ornith` (LOCAL) or `--architect --model $PLANNER_MODEL --editor-model openai/ornith`
(`--planner`); seeds 6 files via `search.py --files`. Env: `OPENAI_API_BASE`, `OPENAI_API_KEY`,
and `ANTHROPIC_API_KEY` for `--planner`.

---

## 13. Operations & troubleshooting

**Start / health / stop**
```bash
bash agent-stack/serve-embed.sh  &   # wait for "listening on"
bash agent-stack/serve-ornith.sh &   # wait for "listening on"
curl -s localhost:8082/v1/embeddings -d '{"model":"nomic-embed","input":["search_document: hi"]}' -H 'content-type: application/json'
nvidia-smi --query-gpu=memory.used --format=csv,noheader
taskkill //F //IM llama-server.exe           # stop both
```

| Symptom | Cause | Fix |
|---|---|---|
| embed server **HTTP 500**, "input … too large … batch 512" | physical batch too small | `-b 8192 -ub 8192` (already set) |
| embed **500** on a big chunk, ctx split into 2048 slots | default parallelism | `--parallel 1` (already set) |
| startup dies: `Unsupported cache type: turbo3` | `LLAMA_ARG_*` env leak | clear `LLAMA_ARG_*` (serve scripts do) |
| chat returns empty `content` | `max_tokens` < thinking budget | raise `max_tokens`, or `--reasoning-budget 0` |
| request hangs ~forever on an image/large prompt | 4-slot split starved the input of ctx | `--parallel 1` + larger `-c` |
| search returns nothing | embed server down / `code_index.db` missing | start :8082, run `index.py` |
| OOM launching the second server | both too big for 8 GB | raise Ornith `-ncmoe`, or lower `-c` |

---

## 14. Scaling & extension

```mermaid
flowchart LR
    S1["~130 LOC<br/>(one unit)"]:::ok --> S2["~20k LOC<br/>(a project)"]:::ok --> S3["~200k LOC<br/>(a system)"]:::warn --> S4["~2M LOC<br/>(kernel-scale)"]:::bad
    S1 -.-> M1["LOCAL: trivial"]
    S2 -.-> M2["LOCAL: repo-map + retrieval; ships"]
    S3 -.-> M3["--planner: Claude plans, local grinds"]
    S4 -.-> M4["process problem: agent per subsystem only"]
    classDef ok fill:#dfd,stroke:#4a4
    classDef warn fill:#ffd,stroke:#aa4
    classDef bad fill:#fdd,stroke:#a44
```

**Known limits / next steps**
- **Incremental indexing** — `index.py` rebuilds the whole DB; add mtime tracking to re-embed only
  changed files.
- **ANN index** — past ~10k chunks, swap brute-force cosine for hnswlib/FAISS.
- **Chunk by symbol** — tree-sitter function/class chunks would beat fixed char windows for recall.
- **More backends** — `search.py`/`index.py` only need an OpenAI `/v1/embeddings` endpoint; any
  embed model works. `aider-local.sh` only needs an OpenAI `/v1/chat/completions` endpoint; swap
  `OPENAI_API_BASE` to route edits to MiMo/Bonsai or a remote.
- **200k+ LOC** — mandatory retrieval + `--planner`; local models handle the parallelizable unit
  edits, the frontier model owns architecture and ambiguous cross-file debugging.
```

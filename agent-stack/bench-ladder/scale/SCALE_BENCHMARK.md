# Scale: where local stops keeping up (~1k-LOC build)

**Question:** The 40-LOC KV store (SDLC) and the ≤6-file ladder found local Pi/Aider+Ornith
*matching* the frontier on quality. Both were small. What happens at **~1k LOC from scratch** —
the scale regime flagged as unreached?

**Answer (2026-10-19): the crossover is here, and it's about *throughput*, not reasoning.** The
frontier (Claude Opus 4.8) wrote a complete **535-LOC** SQL engine passing **41/41** in minutes.
Local Ornith — monolithic *or* decomposed — **could not complete it in a practical budget**.

> Written for: an engineer deciding whether a local 8 GB model can build large systems from scratch.

---

## 1. The task

A mini **SQL query engine** — `Database.execute(sql)` supporting `CREATE TABLE`, `INSERT`
(positional/named, NULL defaults), `SELECT` (`*`/columns, `WHERE` with comparisons + `AND`/`OR`
precedence + parens, `ORDER BY`, `LIMIT`, aggregates `COUNT/SUM/AVG/MIN/MAX`, `GROUP BY`), plus
`DELETE`, `UPDATE`, `SELECT DISTINCT`, and error handling. A real tokenizer + recursive-descent
parser + executor. **41 comprehensive hidden tests.** The frontier reference is **535 dense LOC**
(a looser implementation runs ~800–1200).

---

## 2. Results

| Attempt | Harness | Budget | Outcome |
|---|---|---|---|
| **Frontier (Opus), one-shot** | — | minutes | **535 LOC, 41/41** ✅ |
| Local Ornith, **monolithic** build | Pi | 30 min | 161/535 LOC, no `Database` class, **0/41**, timed out |
| Local Ornith, **decomposed** (stage 1 = basic CREATE/INSERT/SELECT, 8 tests) | Aider | ~11 min | 249 LOC, **2/8**, timed out |

The monolithic build was killed mid-construction (tokenizer + partial parser, never reached the
executor). The decomposed stage-1 build *did* produce code (Aider writes reliably) but was still
iterating toward correctness (2/8) when the clock ran out.

```mermaid
flowchart LR
    A["40-LOC unit<br/>(w/ complete tests)"]:::ok --> B["≤6-file features<br/>(ladder)"]:::ok --> C["~1k-LOC system<br/>from scratch"]:::bad
    A -.-> a["local == frontier (12/12)"]
    B -.-> b["local == frontier (29/29)"]
    C -.-> c["local FAILS to complete<br/>(0/41 monolithic; 2/8 stage-1 decomposed)"]
    classDef ok fill:#dfd,stroke:#4a4
    classDef bad fill:#fdd,stroke:#a44
```

---

## 3. Why — throughput, not reasoning

- It did **not** fail on a hard sub-problem. The monolithic run was *correctly* building
  (tokenizer done, parser underway) when time ran out; the decomposed run was *iterating* toward a
  working basic engine.
- The bottleneck is **completion throughput.** Generating + iterating ~1k coherent LOC at
  **18–34 t/s with per-turn thinking** across many agentic turns is too slow to finish in a usable
  budget. The frontier writes 1k correct LOC in minutes and needs far fewer iterations (higher
  one-shot correctness).
- **Decomposition did not rescue it.** The limit isn't task *size per step* — even the single
  bounded stage 1 (a ~100-LOC basic engine, 8 tests) needs several write→test→fix cycles, and each
  cycle is minutes on local, so it blew the budget at 2/8. Smaller steps don't fix slow steps.

---

## 4. The complete curve (all experiments)

| Scale | Local vs frontier (quality) | Who should do it |
|---|---|---|
| Single function / module | match | local |
| Brownfield fix, multi-file feature (≤6 files) | match (29/29) | local |
| 40-LOC design-from-spec (w/ complete tests) | match (12/12) | local |
| **~1k-LOC system from scratch** | **local can't complete in practical time** | **frontier** (generation) |

**Division of labour, refined by scale:** on bounded tasks, local does ~99% of the compute cheaply
(frontier only supplies the test suite). On large from-scratch builds, that **inverts** — the
frontier must do the bulk generation (fast + correct), because no amount of decomposition makes a
20–40 t/s local model practical for 1k+ LOC. Local's durable sweet spot: **bounded edits / features
/ fixes against a complete test suite.**

---

## 5. Artifacts & reproduction

```
scale/
  SPEC.md            # the spec given to every solver
  ref/engine.py      # frontier reference, 535 LOC, 41/41
  hidden_tests.py    # 41-test grader:  python hidden_tests.py <engine.py>
  staged_tests.py    # 7-stage cumulative grader (for decomposition)
  local_monolithic.py# local Ornith monolithic attempt (161 LOC, 0/41, timed out)
  local_stage1.py    # local Ornith decomposed stage-1 attempt via Aider (249 LOC, 2/8, timed out)
```
Run: `agent-stack/serve-ornith.sh` (:8080), then `python hidden_tests.py ref/engine.py` (41/41).
Local attempts: give a solver SPEC.md + the grader and have it build `engine.py` (expect it not to
finish in <30 min at local speed).

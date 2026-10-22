# Scale: where local stops keeping up (~1k-LOC build)

**Question:** The 40-LOC KV store (SDLC) and the ≤6-file ladder found local Pi/Aider+Ornith
*matching* the frontier on quality. Both were small. What happens at **~1k LOC from scratch** —
the scale regime flagged as unreached?

**Answer (2026-10-19): the crossover is here, and it's about *throughput*, not reasoning.** The
frontier (Claude Opus 4.8) wrote a complete **535-LOC** SQL engine passing **41/41** in minutes.
Local Ornith — monolithic *or* decomposed — **could not complete it in a practical budget**.

> ### ⚠️ MAJOR CORRECTION (2026-10-22) — this study's central finding was a contamination artifact
> The local attempts ran through Pi **without `--no-skills`**, so every turn carried the **164-skill
> `~/.agents/skills/` science pack** (~26.6k tokens, server-attested) — not Pi's, not coding-related.
> The monolithic run reached only 161 LOC / 0/41 and "timed out," which this doc attributed to a
> **throughput wall**.
>
> **Re-run on the genuine harness (`-ns`, 2026-10-22), same 30-min budget:** local Ornith built a
> **711-LOC SQL engine that passes 41/41 hidden tests** — independently re-graded in a fresh process,
> verified as a real tokenizer + recursive-descent parser + executor (no `sqlite3`, no hardcoding),
> and spot-checked on ad-hoc queries outside the grader. **The "~1k-LOC-from-scratch is the wall;
> local can't complete it" conclusion is overturned.**
>
> **What survives:** a **speed** gap — local used the full ~30 min where the frontier takes minutes.
> So the honest residual is *wall-clock throughput, not capability*: local reaches frontier
> **correctness** at this scale, several-fold slower. **Now confirmed n=3** (711/664/702 LOC, all
> **41/41**, 21–30 min each). It does **not** speak to large *existing* repos (the Click 13k-LOC fix
> is a separate harness/scoping result — see `../CORRECTED_FINDINGS.md`). The §2–§4 numbers and
> "division of labour inverts" verdict below are the contaminated version, kept for the record.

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
| **Local Ornith, monolithic, genuine `-ns` harness (2026-10-22)** | Pi | ~30 min | **711 LOC, 41/41** ✅ (re-graded, verified) |
| Local Ornith, monolithic, *contaminated* (old) | Pi | 30 min | ~~161 LOC, no `Database`, 0/41, timed out~~ (24k-skills artifact) |
| Local Ornith, **decomposed** (stage 1, 8 tests), *contaminated* (old) | Aider | ~11 min | ~~249 LOC, 2/8, timed out~~ (not yet re-run clean) |

The monolithic build was killed mid-construction (tokenizer + partial parser, never reached the
executor). The decomposed stage-1 build *did* produce code (Aider writes reliably) but was still
iterating toward correctness (2/8) when the clock ran out.

```mermaid
flowchart LR
    A["40-LOC unit<br/>(w/ complete tests)"]:::ok --> B["≤6-file features<br/>(ladder)"]:::ok --> C["~1k-LOC system<br/>from scratch"]:::bad
    A -.-> a["local == frontier (12/12)"]
    B -.-> b["local == frontier (29/29)"]
    C -.-> c["CORRECTED -ns: local 41/41<br/>(711 LOC, ~30 min vs frontier minutes)"]
    classDef ok fill:#dfd,stroke:#4a4
    classDef bad fill:#fdd,stroke:#a44
```

---

## 3. Why — throughput, not reasoning

> **⚠️ Corrected (2026-10-22):** this section's premise — that local *couldn't complete* — was the
> contaminated result. It was right that the bottleneck is **throughput, not reasoning**, but wrong
> that throughput *blocked completion*. Clean, local **did** complete (711 LOC, 41/41) in ~30 min. So
> throughput sets a **speed** gap vs the frontier's minutes, not a capability ceiling at this scale.
> The analysis below is still useful for *why local is slower*; ignore its "couldn't finish" framing.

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
| **~1k-LOC system from scratch** | ~~local can't complete~~ → **match on correctness (711 LOC, 41/41, `-ns`)**, local ~30 min vs frontier minutes | **either** — local if time allows, frontier for speed |

**Division of labour, refined by scale:** on bounded tasks, local does ~99% of the compute cheaply
(frontier only supplies the test suite). On large from-scratch builds, that **inverts** — the
frontier must do the bulk generation (fast + correct), because no amount of decomposition makes a
20–40 t/s local model practical for 1k+ LOC. Local's durable sweet spot: **bounded edits / features
/ fixes against a complete test suite.**

> **⚠️ Corrected (2026-10-22):** the "inverts — frontier must do the generation" claim is **wrong** —
> it was based on the contaminated run. On the genuine `-ns` harness, local built the full 711-LOC
> engine to **41/41** within the same budget. The division of labour does **not** invert on
> correctness at ~1k LOC; it shifts only on **speed** (local ~30 min vs frontier minutes). Reach for
> the frontier here when wall-clock matters, not because local "can't." (Large *existing* repos are a
> separate question — see the Click test in the final write-up.)

---

## 5. Artifacts & reproduction

```
scale/
  SPEC.md            # the spec given to every solver
  ref/engine.py      # frontier reference, 535 LOC, 41/41
  hidden_tests.py    # 41-test grader:  python hidden_tests.py <engine.py>
  staged_tests.py    # 7-stage cumulative grader (for decomposition)
  local_ns_monolithic.py # CORRECTED (2026-10-22): local Ornith via genuine -ns harness, 711 LOC, 41/41 ✅
  local_monolithic.py# OLD contaminated attempt (161 LOC, 0/41, timed out — skills-loaded)
  local_stage1.py    # OLD contaminated decomposed stage-1 via Aider (249 LOC, 2/8 — not yet re-run clean)
```
Run: `agent-stack/serve-ornith.sh` (:8080), then `python hidden_tests.py ref/engine.py` (41/41) and
`python hidden_tests.py local_ns_monolithic.py` (41/41 — the verified local build).
**Corrected local build:** genuine Pi harness (`pi --print -a -ns`), fresh dir (avoids Pi's
stale-session-per-cwd hang), ~30-min budget — produced the full engine and passed all 41. The old
"expect it not to finish" note applied only to the contaminated runs.

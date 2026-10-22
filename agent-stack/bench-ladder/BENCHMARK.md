# Local vs. Frontier: a 7-tier coding-complexity benchmark

**Question:** At what level of coding task does a fully-local setup (Pi + Ornith on an 8 GB GPU)
stop matching a frontier model, and where does it still hold?

**Headline result (2026-10-19):** across a 7-tier ladder from a single function up to an ambiguous
judgement task and a coherent 6-file feature, **local Pi+Ornith matched the frontier reference
(Claude Opus 4.8) on correctness at every tier — 29/29 vs 29/29.** The only measured difference was
**speed** (minutes vs seconds), and a large chunk of that turned out to be a fixable config bug.
The crossover the benchmark was built to find **was not reached.**

> ### ⚠️ Correction (2026-10-22) — the wall-clock numbers below were contaminated
> The original Pi runs (`run_pi.sh`) did **not** pass `--no-skills`, so Pi loaded **164 third-party
> skills from `~/.agents/skills/`** (an installed computational-science pack — `biopython`, `qiskit`,
> `rdkit`, … — **none coding-related, not part of Pi**) into every request. That added **~26,600
> tokens** (server-attested) to each prompt vs **~1,760** for Pi's genuine harness. The "~3–5 min/tier,
> local is slow" story below is largely that overhead.
>
> **Re-run on the genuine harness (`-ns`, `run_pi_ns.sh`, 2026-10-22):** same tasks, same graders,
> **still 29/29 correctness**, but **L1–L5 total 1,188 s → 167 s (~7× faster)**. Per-tier wall-clock:
> L1 **17 s**, L2 **50 s**, L3 **25 s**, L4 **32 s**, L5 **43 s**, L6 **40 s**, L7 **73 s**. The
> "minutes vs seconds" speed gap is mostly an artifact of the contamination, not the model.
> See the correction banners in `sdlc/SDLC_BENCHMARK.md` and `scale/SCALE_BENCHMARK.md` — the same bug
> inflated those studies, and the scale result changes materially.

> Written for: an engineer evaluating whether a local LLM can do real coding work on this hardware.

---

## 1. Setup

| | |
|---|---|
| **Hardware** | RTX A4000 Laptop, 8 GB VRAM (Ampere, sm_86) + 64 GB RAM, Windows |
| **Local condition** | **Pi** v1.3.0 (`pi --print -a --model llama-server/ornith`) driving **Ornith-1.5-35B-A3B** Q4_K_M via turboquant `llama-server` (DFlash spec-decode, `-ncmoe 32`, turbo3 V-cache, `--reasoning-budget 2000`), OpenAI endpoint on `:8080` |
| **Frontier reference** | **Claude Opus 4.8** solving the same tasks directly |
| **Grader** | identical `pytest` suite per tier; objective pass/fail; both conditions operate on identical starting directories |

**Fairness controls:** same task dirs (`work_pi/` vs `work_opus/`), same hidden-to-the-solver nothing
(both saw the same PROMPT), same tests, same grader. Pi ran agentically (read/edit/bash tools);
Opus edited directly. Scores are from running the tests, never from reading the code.

---

## 2. The ladder

```mermaid
flowchart LR
    L1["L1 single function<br/>greenfield"]:::a --> L2["L2 single-file module<br/>greenfield"]:::a --> L3["L3 brownfield fix<br/>agentic"]:::a --> L4["L4 multi-file feature<br/>agentic"]:::a --> L5["L5 long-horizon refactor<br/>agentic"]:::a --> L6["L6 ambiguous / judgement"]:::b --> L7["L7 6-file feature<br/>coherence at scale"]:::b
    classDef a fill:#def,stroke:#49c
    classDef b fill:#fed,stroke:#c84
```

| Tier | Task | Stresses | Start state | Tests |
|---|---|---|---|---|
| **L1** | implement `roman_to_int` | raw generation | empty | 1 test / 8 cases |
| **L2** | `Calc.eval` expression parser (no `eval()`) | one-shot design | empty | 1 test / 10 cases |
| **L3** | fix 2 bugs in `discount.py` | read→edit→test loop | 3 failing tests | 3 tests |
| **L4** | add `Store.search()` across files | cross-file edit | passing base | 4 tests |
| **L5** | refactor `calc` to a registry + 2 new ops | multi-file + keep-green | existing pass, plugins fail | 5 tests |
| **L6** | add "sensible" validation to `register_user` | **judgement under ambiguity** | 6 failing | 7 tests |
| **L7** | add `priority` to a 6-file package end-to-end | **coherence at scale** | existing pass, priority errors | 8 tests |

L6 is deliberately **underspecified** ("use your judgement about what counts as invalid"); the hidden
grader encodes the standard set an experienced engineer would infer (empty/whitespace/None name,
malformed email, short password). L7 requires coordinated edits to models / validators / store /
serializers / filters / service **without breaking** the existing suite.

---

## 3. Results

| Tier | Opus 4.8 (frontier) | Pi + Ornith (local) | Pi wall-clock\* |
|---|---|---|---|
| L1 single function | 1/1 | **1/1** | 306 s |
| L2 single-file module | 1/1 | **1/1** | 296 s |
| L3 brownfield fix | 3/3 | **3/3** | 152 s |
| L4 multi-file feature | 4/4 | **4/4** | 198 s |
| L5 long-horizon refactor | 5/5 | **5/5** | 236 s |
| L6 ambiguous / judgement | 7/7 | **7/7** | fast\*\* |
| L7 6-file feature | 8/8 | **8/8** | fast\*\* |
| **Total** | **29/29** | **29/29** | — |

\* L1–L5 ran at `-c 131072` (before the speed fix below). \*\* L6–L7 ran at `-c 32768` (post-fix, ~2× faster).
Opus solved every tier in seconds.
**⚠️ These wall-clock numbers are contaminated (skills loaded) — see the correction banner at top. Genuine-harness
times: L1 17 s · L2 50 s · L3 25 s · L4 32 s · L5 43 s · L6 40 s · L7 73 s (same 29/29).**

**Both conditions passed every test at every tier.** The frontier reference did not out-score the
local setup anywhere on this ladder, including the two tiers (L6, L7) built specifically to expose a gap.

---

## 4. The speed investigation

> **⚠️ Correction:** this section found a *real* `-c 131072` decode penalty, but it **missed the bigger
> cause** — the 24k-token skills contamination (see top banner). Both compound: on the genuine harness
> at `-c 32768`, tiers run in 17–73 s, not 3–5 min. The decode table below is still accurate for the
> context-size effect in isolation.

Pi+Ornith was correct but slow (~3–5 min/tier) **in the contaminated runs**. Direct measurement of Ornith found one cause:

| Config | Decode | Note |
|---|---|---|
| `-c 131072`, `--reasoning-budget 2000` | **17.9 t/s** | the ladder's original config |
| `-c 131072`, `--reasoning-budget 0` | 17.8 t/s | thinking budget is **not** the bottleneck (saved 6 s) |
| **`-c 32768`**, `--reasoning-budget 2000` | **34.4 t/s** | **~2× faster** — generated *more* tokens in *less* time |

**Root cause:** allocating a 128k KV cache on an 8 GB card with MoE offload roughly halves decode.
Agentic loops only need ~32k (repo-map + a few files), so **`-c 32768` is the right default** — baked
into `serve-ornith.sh` (overridable with `ORNITH_CTX=131072` for whole-codebase reads). This is a
configuration bug, not a capability limit.

---

## 5. Interpretation

**What the benchmark establishes.** For the bread-and-butter of real coding — functions, modules,
bug-fixes, multi-file features, and *inferrable* judgement calls — a local 35B (Ornith) under a lean
harness (Pi) produces **frontier-quality code**. The gap is modest **speed** (minutes vs seconds),
now roughly halved by the context fix, plus the inherent privacy/cost advantages of running locally.

**What it does NOT establish (threats to validity).** The crossover was not found because the tasks,
though spanning complexity, stay inside a regime both models handle:

1. **Bounded scale.** L7 is 6 files / ~80 LOC of edits. Frontier separation is expected at
   **50+ files / 10k+ LOC** that must be *navigated*, not just edited.
2. **Shallow ambiguity.** L6's "sensible validation" is *inferrable* — a good engineer and Ornith
   converge on the same standard set, so it didn't actually discriminate. Genuinely hard ambiguity
   (conflicting requirements, no clean right answer) was not tested.
3. **Visible tests on L1–L5.** The agent could target given tests. (L6/L7 graders were not shown to
   the solver, which is closer to real conditions — and the local setup still matched.)
4. **Short horizons.** The longest task was ~6 coordinated edits; divergence is expected over
   **dozens of steps** where small errors compound.
5. **No novel reasoning.** All tasks are standard patterns, not research-grade algorithmic design.

**Where the real crossover lives:** large-codebase navigation, deep ambiguity, very long horizons,
and novel hard reasoning — none of which a quick synthetic ladder reaches.

---

## 6. Reproduction

```
ladder/
  scaffold.py        # creates tiers L1–L5 (+ starting files + pytest graders)
  scaffold_hard.py   # creates tiers L6–L7
  run_pi.sh          # ORIGINAL runner — NO -ns, loads the 164-skill pack (contaminated; slow)
  run_pi_ns.sh       # CORRECTED runner (2026-10-22) — genuine Pi harness (-ns), L1–L7, ~7× faster
  run_pi_hard.sh     # runs Pi+Ornith on L6–L7
  work_pi/           # Pi+Ornith's solutions (as graded)
  work_opus/         # Opus's solutions (as graded)
```
Run: start `agent-stack/serve-ornith.sh` (`:8080`), then `python scaffold.py && python scaffold_hard.py`,
then `bash run_pi.sh` / `bash run_pi_hard.sh`. Opus solutions were authored directly and graded with the
same `pytest` suites.

---

## 7. Conclusion

> On a 7-tier ladder from a single function to a coherent 6-file feature with hidden-to-the-solver
> tests, **local Pi+Ornith matched frontier Claude Opus on correctness — 29/29 — differing only in
> speed.** For the large majority of bounded, well-posed coding tasks, the local 8 GB setup is
> frontier-competitive on *quality*; the frontier's premium is speed and the hard/large/ambiguous
> tail that this benchmark did not reach.

**Follow-up — done, and it found the crossover:** the SDLC design-from-spec test
([sdlc/SDLC_BENCHMARK.md](sdlc/SDLC_BENCHMARK.md)) — implement a nested-transaction store graded by a
**hidden** suite — separated them where this ladder couldn't: **Ornith 10/12 vs Opus 12/12** one-shot
(a base-level delete-sentinel invariant it missed), but **12/12 after one round of test-driven
self-debug.** Confirms the thesis: the frontier's edge is *one-shot design precision on unguarded
edges*, and it closes once tests are in the loop.

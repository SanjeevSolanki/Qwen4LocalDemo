# Corrected findings — local-vs-frontier coding, re-measured clean (2026-10-22)

> Written for: an engineer (and future-me) deciding how far to trust a local 8 GB model on real
> coding work. This supersedes the headline conclusions of `BENCHMARK.md`, `sdlc/SDLC_BENCHMARK.md`,
> and `scale/SCALE_BENCHMARK.md` where they conflict. Every number here is from a command whose
> output was captured — server token counts from `llama-server`'s own log, scores from graders run
> in fresh processes.

## TL;DR

Earlier runs of this study were **contaminated** and understated the local setup. After fixing two
bugs (below) and re-measuring, a local **Ornith-1.5-35B-A3B** on an **8 GB RTX A4000 laptop**, under
the lean **Pi** harness, matches frontier **Claude Opus 4.8** on **correctness** across every task
tier we built — from a single function to a **~700-LOC SQL engine written from scratch** — and even
fixes a one-line bug in a **13k-LOC** real repo with no regressions. The **only** durable gap left is
**wall-clock speed** (local takes minutes–tens-of-minutes where the frontier takes seconds–minutes).

## What was wrong (methodology bugs)

1. **Skills contamination (the big one).** The Pi run scripts omitted `--no-skills`, so Pi loaded
   **164 third-party skills** from the shared `~/.agents/skills/` directory into every request. These
   are the Anthropic *hugging-science* pack (`biopython`, `qiskit`, `rdkit`, lab-automation, …) —
   **not part of Pi, not coding skills, installed separately.** Pi (like Claude Code) uses
   progressive disclosure, so this was a *name+description routing table*, not full bodies — but at
   164 entries it was **26,619 tokens/request** (server-attested) vs **1,748** for the genuine
   harness. That ~25k/turn overhead is what made local look "slow" and "unable to finish."
   **Fix:** `-ns` (it loads none of them; they were never Pi's). Verified: genuine prompt ≈ 1.75k tok.

2. **Stale-session hang.** Pi keys a session to the working directory. A crashed/empty-prompt run
   leaves a locked session for that cwd; subsequent runs in the *same* cwd hang before contacting the
   model (0-byte output, 0% GPU). This produced several "timeouts" misread as model/harness failure.
   **Fix:** run each task in a fresh directory.

Neither bug is a capability limit. Both were in the harness plumbing.

## Corrected results (all on the genuine `-ns` harness, graded by hidden tests)

| Experiment | Size | Frontier (Opus) | Local (Pi+Ornith), corrected | Was recorded as |
|---|---|---|---|---|
| **Ladder L1–L7** | 5–80 LOC edits | 29/29 | **29/29**, 17–73 s/tier | 29/29 but "3–5 min/tier" (contaminated wall-clock) |
| **SDLC one-shot** (direct API, uncontaminated) | ~40–60 LOC, 1 class | 12/12 | 10/12 one-shot | *(unchanged — this used no Pi)* |
| **SDLC autonomous self-debug** | ~40–60 LOC | — | **12/12 (3/3 lean runs)**, 81–158 s | "11/12, oscillated, never cleanly 12/12" |
| **Scale: SQL engine from scratch** | ~700 LOC, 41 tests | 535 LOC, 41/41, minutes | **41/41 (3/3 runs)**, 664–711 LOC, 21–30 min | "0/41, the wall, can't complete" |
| **Click bug-fix in real repo** | 13k LOC, 2185 tests | 1-char fix, all pass | **fix correct, 2185 pass, 0 regress, 125 s** | "Aider+Ornith timed out 15 min" |

### Detail: the scale result (the biggest correction)
Local built a complete mini-SQL engine (tokenizer + recursive-descent parser with correct
AND/OR/paren precedence + executor; CREATE/INSERT/SELECT/WHERE/GROUP BY/aggregates/ORDER BY/LIMIT/
DELETE/UPDATE/DISTINCT) that passes all 41 hidden tests, **3 independent times**. Verified genuine:
re-graded in a fresh process, no `sqlite3`, no hardcoded outputs, correct on ad-hoc queries outside
the grader. Artifact: `scale/local_ns_monolithic.py` (711 LOC, re-grades 41/41 from its committed
path). The committed `SCALE_BENCHMARK.md` "~1k-LOC is the wall" conclusion is **overturned**.

## Honest bounds — what this does NOT prove

- **Speed gap is real and unfixed.** Local matches on *correctness*, not wall-clock: ~21–30 min for
  the 700-LOC build vs the frontier's minutes; tens of seconds vs seconds elsewhere. If latency
  matters, the frontier still wins. This is throughput (18–34 t/s decode on 8 GB with MoE offload),
  not capability.
- **Click is a harness/scoping result, NOT a contamination result.** The original Click failure used
  **Aider**, which is *not* affected by the `~/.agents/skills` bug. The 125 s success came from (a)
  Pi's native tool-calling, (b) the `-c 32768` speed fix, and (c) **a prompt that named the failing
  test**. So the fair claim is: *given a named failing test, local localizes+fixes a one-line bug in
  a 13k-LOC repo fast with no regressions* — a realistic workflow, but not "discovered the bug
  unaided," and it says nothing about the skills bug.
- **Sample sizes.** Scale is n=3 (robust); autonomous SDLC n=4 (3 lean + 1 hinted, all 12/12); Click
  n=1. Larger/novel tasks (50+ files, genuinely ambiguous specs, research-grade algorithms) remain
  untested.
- **One task each at the top end.** The 700-LOC engine and the 13k-LOC fix are each a single task;
  they establish feasibility, not a distribution.

## Practical guidance (revised)

- For bounded coding — functions, modules, bug-fixes, multi-file features, design-from-spec up to
  ~hundreds of LOC — **run it locally.** Quality is frontier-grade; you pay only time.
- Use **Pi with `-ns`** (genuine harness) and **`-c 32768`**; run each task in a **fresh dir**. Do not
  install the science-skills pack into `~/.agents/skills/` if you want fast coding — or keep it and
  always pass `-ns`.
- Reach for the frontier when **wall-clock latency** matters, or for the untested hard/large/novel
  tail. A frontier-written test suite is still a useful *one-shot* correctness guarantee but is **not
  required** for local to reach parity on bounded tasks.

## Reproduction

- Ladder: `bench-ladder/run_pi_ns.sh` (genuine `-ns`, L1–L7).
- SDLC autonomous: spec-only prompt → Pi `-ns` writes `store.py` + own tests, iterates; grade with
  `sdlc/grade_code.py`.
- Scale: Pi `-ns` builds `engine.py` from `scale/SPEC.md`; grade `scale/hidden_tests.py`. Verified
  build: `scale/local_ns_monolithic.py`.
- Click: reset `src/click/types.py` to the buggy baseline, Pi `-ns` with the named failing test;
  grade `PYTHONPATH=src python -m pytest 'tests/test_types/test_IntRange.py::test_range[type8-5-4]'`
  and the full suite.

All local runs: Ornith-1.5-35B-A3B Q4_K_M via turboquant `llama-server` (DFlash, `-ncmoe 32`, turbo3
V-cache, `--reasoning-budget 2000`, `-c 32768`) on `:8080`; `pi --print -a -ns --model
llama-server/ornith`.

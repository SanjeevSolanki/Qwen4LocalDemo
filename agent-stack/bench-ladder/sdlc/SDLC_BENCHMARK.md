# SDLC design-from-spec: where the frontier gap finally appears

**Question:** The 7-tier coding ladder couldn't separate local Pi+Ornith from frontier Claude Opus
(29/29 tie) — but it handed the solver the tests. Does a gap appear on an **SDLC-style task**:
implement a spec'd system graded by a **hidden** test suite, where the agent must get the design
right from the prose alone?

**Answer (2026-10-19): yes — and it's precisely diagnostic.** One-shot from spec, **Ornith scored
10/12 vs Opus 12/12**, missing two delete edge-cases. Shown the two failing tests, **Ornith self-
debugged to 12/12 in one round (76 s).** So the frontier's edge is real but thin: *one-shot design
precision on unguarded edge cases*, and it **closes completely once tests are in the loop.**

> ### ⚠️ Correction (2026-10-22) — §4's "autonomous never reached 12/12" was contaminated
> §1–§3 used the **direct API** (no Pi), so they are **unaffected**: Ornith one-shot 10/12, Opus 12/12
> stand. **But §4's autonomous self-debug ran through Pi *with* the 164-skill `~/.agents/skills/`
> contamination** (~26.6k tokens/turn, server-attested) — which is why it "timed out mid-fix at 900 s"
> and only reached 11/12 (the oscillation / "thorough ≠ complete" story).
>
> **Re-run on the genuine harness (`-ns`, 2026-10-22):** autonomous Pi+Ornith reaches **12/12** — and
> it is **robust**: with a lean prompt (spec only, *no* edge-case hints) it scored **12/12 on 3/3
> independent runs** (own suites of 16–26 tests, 81–158 s each), plus 12/12 on a hinted run. The
> "autonomous local can't cleanly reach parity, you need frontier-written tests" conclusion (§4
> capstone) is **overturned**: autonomous local *does* reach 12/12 on its own once it isn't throttled
> by the contamination. Frontier-written tests still help as a one-shot guarantee but are **not
> required** for parity on this ~50-LOC task. See the fuller correction in §4.

> Written for: an engineer deciding how far to trust a local model on design-from-spec work.

---

## 1. Task & method

- **Spec (prose only):** implement `TransactionalStore` — an in-memory KV store with **nested
  transactions** (`set/get/delete/begin/commit/rollback`); deletes must be tracked through nesting,
  `commit` merges one level down, `rollback` discards. (Full spec in `sdlc_bench.py`.)
- **Grader:** **12 hidden tests** the solver never sees — basic, delete, no-txn, rollback, commit,
  nested read/rollback/commit-chain, delete-rollback, delete-commit, new-key-rollback, deep-commit-to-base.
- **Conditions:** Ornith-1.5-35B-A3B via `sdlc_bench.py` on `:8080` (single-shot, temp 0.2) vs
  Claude Opus 4.8 authoring directly. Both graded by the identical 12 tests (`grade_code.py`).

---

## 2. Results

```mermaid
flowchart LR
    S["spec (prose)"] --> O["Ornith one-shot"]:::w
    S --> P["Opus one-shot"]:::g
    O -->|"10/12"| G["gap:<br/>t_delete, t_delete_commit"]:::w
    P -->|"12/12"| OK["correct"]:::g
    G -->|"feed 2 failing tests"| SD["Ornith self-debug"]:::g
    SD -->|"12/12 (76s)"| OK
    classDef g fill:#dfd,stroke:#4a4
    classDef w fill:#fed,stroke:#c84
```

| Condition | Score | Time | Missed |
|---|---|---|---|
| **Opus (frontier), one-shot** | **12/12** | seconds | — |
| **Ornith (local), one-shot** | **10/12** | 106 s | `t_delete`, `t_delete_commit` |
| **Ornith + self-debug** (*privileged* — handed the 2 failing hidden tests) | **12/12** | +76 s | — |

*The self-debug row is **privileged**: it used knowledge of the hidden tests, which a real deployment
wouldn't have. §4 runs the honest, autonomous version.*

---

## 3. The exact design flaw

Both implementations masked deleted keys with a `_DELETED` sentinel inside transactions. The gap is
**one invariant Ornith didn't maintain: *the base store must never hold a sentinel.***

**Ornith (10/12):**
```python
def delete(self, key):
    self._current()[key] = self._DELETED   # at base level -> writes _DELETED INTO base
def get(self, key):
    ...
    return self._base.get(key, None)       # returns the raw sentinel, not None
def commit(self):          # to base:
    self._base.update(scope)                # copies sentinels into base verbatim
```
`delete('a')` with no transaction leaves `base['a'] = _DELETED`, so `get('a')` returns the sentinel
**object** instead of `None`. Same path when a delete is committed down to base.

**Opus (12/12)** enforced the invariant at both boundaries:
```python
def delete(self, key):
    if self._stack: self._current()[key] = self._DELETED
    else:           self._base.pop(key, None)     # base: real removal
def commit(self):          # to base:
    if into_base:   target.pop(k, None)           # sentinel -> removal
```

Ornith got all the *hard-looking* cases right (nested rollback, nested commit chains, deep
commit-to-base, delete-then-rollback). It slipped only on the **unguarded edge** — the base-level
sentinel boundary — a global-consistency detail that must hold across three methods at once.

---

## 4. Autonomous self-fixing — the honest test

> **⚠️ Correction (2026-10-22): the result in this section is a contamination artifact — superseded.**
> This run went through Pi *with* the 164-skill `~/.agents/skills/` science pack (~26.6k tokens/turn,
> server-attested), which is why it **"timed out @ 900 s mid-fix"** and stalled at **11/12**. That was
> a *throttling* failure, not the coverage-gap limit described below. On the **genuine harness
> (`-ns`)**, autonomous Pi+Ornith reaches **12/12 — robustly: 3/3 independent lean-prompt runs**
> (spec only, no edge-case hints; own suites of 16–26 tests; 81–158 s each), plus 12/12 on a hinted
> run. Finding #2 below ("thorough ≠ complete; regresses `t_nested_read`") **did not reproduce** once
> the loop had time to converge. Finding #1 (its self-written tests are genuinely adversarial) still
> holds. **Net: autonomous local reaches frontier parity on this ~50-LOC task without any peeking.**
> The table and "never cleanly reached 12/12" verdict below reflect the contaminated run — kept for
> the record, not as the finding.

The §2 self-debug was **privileged**: we handed Ornith the two failing hidden tests. A real
deployment can't do that — the tests are hidden, so the agent must **write its own tests**, run them,
and discover bugs itself. The open risk is the **self-consistency trap**: an agent can't test for a
case it didn't think of, so the bug and the missing test may share a blind spot.

**Experiment:** give Pi+Ornith the spec and nothing else; have it implement `store.py`, write its own
`test_store.py`, and self-debug until *its own* tests pass. Then grade with the hidden 12-suite.

| Stage | Pi's own tests | Hidden suite | Note |
|---|---|---|---|
| implement + write own tests (timed out @900 s) | 27/33 pass | 10/12 | ran out of time mid-fix |
| finish fixing its own failures | **33/33 pass** | **11/12** | fixed deletes, **regressed `t_nested_read`** |

**Two findings, one expected-wrong, one subtler:**

1. **No self-consistency trap (my prediction was wrong).** Ornith's 33 self-written tests *did*
   include the base-level delete cases — `test_delete_makes_key_absent` and
   `test_delete_in_transaction_reads_none_until_commit` are exactly the hidden `t_delete` /
   `t_delete_commit`, and they correctly **failed** on its buggy code. Its self-testing was genuinely
   adversarial; it **self-identified** the bug.
2. **But thorough ≠ complete.** When it fixed the delete bug, the fix **regressed `t_nested_read`**
   (previously passing) — and **its own 33 tests didn't cover that case**, so the regression shipped
   undetected. It reached 33/33 on its own tests but **only 11/12 on the hidden suite**, now missing a
   *different* case. **Autonomous Pi+Ornith never cleanly reached 12/12** — it oscillated: fixed 2,
   broke 1.

### Capstone — frontier writes the tests, local implements (proven)
The autonomous run fell short because the *local* model's self-written tests had a coverage gap. The
decisive test: a frontier model writes a **complete, adversarial** suite (from the spec,
**independent** of the hidden grader — 23 different tests, pre-validated to pass a known-good
implementation *and* to catch the one-shot bug), and **local Ornith implements against it**. Ornith
made all **23/23** frontier tests pass and then scored **12/12 on the independent hidden suite** —
full parity. A *complete* suite forced a correct design, covering both edges (base-delete *and*
innermost nested-read) that had defeated the autonomous run. (Artifacts: `hybrid/claude_tests.py`,
`hybrid/store.py`.)

### The real conclusion

> **⚠️ Corrected (2026-10-22).** The autonomous row below was re-measured on the genuine `-ns` harness
> and is now **12/12 (3/3 lean runs)**, not 11/12. The "self-written tests are necessary but not
> sufficient" claim is **overturned** for this task.

| Condition | Hidden score | Why |
|---|---|---|
| Opus one-shot | **12/12** | frontier design precision |
| Ornith one-shot (direct API) | 10/12 | missed base-level delete-sentinel invariant |
| Ornith + its **own** tests (autonomous, contaminated — old) | ~~11/12~~ | throttled run, timed out mid-fix |
| **Ornith + its own tests (autonomous, genuine `-ns`)** | **12/12** (3/3) | converges once not throttled; self-tests *were* adversarial |
| **Ornith + frontier-written tests** | **12/12** | complete coverage → parity (still works; no longer the *only* path) |

> Corrected reading: a local model self-identifies its bugs well **and**, given a harness that lets its
> self-debug loop actually finish, fixes them to **full parity on this ~50-LOC task without peeking**.
> A frontier-written (or human-owned) test suite is still a useful **one-shot guarantee** — it forces
> correctness in a single pass rather than several iterations — but it is **not required** for parity
> here. The original "self-written tests are necessary but not sufficient" conclusion was an artifact
> of the contaminated run timing out before it converged.

**Practical rule (refined):** run local for the implement+fix grind, but let a frontier model (or a
human) own the **test suite**. In `agent-stack`, point `--planner` (Claude) at *writing the tests*,
then let local Ornith implement and iterate against them.

### Combined verdict (ladder + SDLC) — corrected 2026-10-22
> **With a complete test to target, local Pi+Ornith == frontier (ladder 29/29; SDLC 12/12).** **Left
> to design from spec *and test itself*, local now also reaches parity on the genuine harness — one-shot
> 10/12, but autonomous self-debug 12/12 (3/3).** The frontier's durable edge narrows to *one-shot
> design precision* (getting it right in a single pass) and *raw speed*; on correctness, given a few
> self-debug iterations, local closes the gap on tasks of this size. *(Original verdict said autonomous
> local "trails at 11/12 with a fix-induced regression" — that was the contaminated run; see §4 banner.)*

---

## 5. Artifacts & reproduction

```
sdlc/
  sdlc_bench.py     # spec + 12 hidden tests; runs a model on :8080 (single-shot)
  grade_code.py     # standalone grader (same 12 tests) for any solution file
  opus_sdlc.py      # Opus solution (12/12)
  ornith_code.py    # Ornith one-shot (10/12)
  ornith_fixed.py   # Ornith after self-debug (12/12)
  selfdebug.py      # privileged self-debug driver (feeds the 2 failing tests back) -> 12/12
  sdlc_ornith.json  # Ornith run record (score, time, fails, code)
  auto/             # AUTONOMOUS run (§4): spec.md only -> Ornith wrote store.py + test_store.py
    store.py        #   its implementation (own 33 tests pass, hidden suite 11/12)
    test_store.py   #   its 33 self-written tests (caught the delete bug; missed the nested-read regression)
  hybrid/           # CAPSTONE (§4): frontier writes tests, local implements -> 12/12
    claude_tests.py #   frontier-written adversarial suite (23 tests, independent of the hidden grader)
    store.py        #   Ornith's implementation against it (23/23 frontier, 12/12 hidden)
```
Run: start `agent-stack/serve-ornith.sh`, then `python sdlc_bench.py out.json` (Ornith), author the
Opus solution directly, grade both with `python grade_code.py <file>`, then `python selfdebug.py`.

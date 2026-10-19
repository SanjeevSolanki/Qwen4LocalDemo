# SDLC design-from-spec: where the frontier gap finally appears

**Question:** The 7-tier coding ladder couldn't separate local Pi+Ornith from frontier Claude Opus
(29/29 tie) — but it handed the solver the tests. Does a gap appear on an **SDLC-style task**:
implement a spec'd system graded by a **hidden** test suite, where the agent must get the design
right from the prose alone?

**Answer (2026-10-19): yes — and it's precisely diagnostic.** One-shot from spec, **Ornith scored
10/12 vs Opus 12/12**, missing two delete edge-cases. Shown the two failing tests, **Ornith self-
debugged to 12/12 in one round (76 s).** So the frontier's edge is real but thin: *one-shot design
precision on unguarded edge cases*, and it **closes completely once tests are in the loop.**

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
| **Ornith + self-debug** (shown the 2 failing tests) | **12/12** | +76 s | — |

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

## 4. Interpretation

- **The crossover is specific:** it appears on **one-shot design-from-spec with hidden tests and a
  subtle global invariant** — not on tasks with a visible target (the ladder tied 29/29).
- **It's a near-miss, not a chasm:** 10/12, and the bug is **localizable** — one round of
  test-driven self-debug fixed it (→ 12/12). This is the *fixable* class of bug (cf. the
  un-localizable Manacher index-mapping bug that self-debug could **not** fix in earlier work).
- **Practical rule:** don't ship local-model code generated from a spec **without a real (ideally
  adversarial) test suite + a debug loop.** With tests in the loop, local closes the gap; *without*
  them, the frontier's one-shot design precision wins.

### Combined verdict (ladder + SDLC)
> **With a test to target, local Pi+Ornith == frontier (ladder 29/29).** **One-shot from spec with
> hidden edges, local trails slightly (SDLC 10/12 vs 12/12) — a localizable gap that a test-driven
> loop closes (→ 12/12).** The frontier's durable edge is *one-shot design precision*; give the
> local model tests and a loop and it catches up.

---

## 5. Artifacts & reproduction

```
sdlc/
  sdlc_bench.py     # spec + 12 hidden tests; runs a model on :8080 (single-shot)
  grade_code.py     # standalone grader (same 12 tests) for any solution file
  opus_sdlc.py      # Opus solution (12/12)
  ornith_code.py    # Ornith one-shot (10/12)
  ornith_fixed.py   # Ornith after self-debug (12/12)
  selfdebug.py      # the self-debug driver (feeds the 2 failing tests back)
  sdlc_ornith.json  # Ornith run record (score, time, fails, code)
```
Run: start `agent-stack/serve-ornith.sh`, then `python sdlc_bench.py out.json` (Ornith), author the
Opus solution directly, grade both with `python grade_code.py <file>`, then `python selfdebug.py`.

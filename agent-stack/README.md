# agent-stack — local agentic coder + retrieval (8 GB box)

A fully-local "write/fix code over a real repo" stack: **Aider** (edit→test loop + repo-map)
driven by **Ornith** on turboquant, with **nomic-embed** semantic retrieval over the codebase.
No cloud calls. Verified end-to-end 2026-10-18 (Aider generated + applied an edit via local Ornith).

## Pieces
| File | What |
|---|---|
| `serve-ornith.sh` | Ornith-1.5-35B-A3B (DFlash) as OpenAI chat endpoint on **:8080**, `--reasoning-budget 2000` (snappy) |
| `serve-embed.sh`  | nomic-embed as `/v1/embeddings` on **:8082** (`--parallel 1 -ub 8192`, else it 500s — see note) |
| `index.py`        | walk repo → char-budget chunks (~1500 chars, nomic ctx is 2048 tok) → `code_index.db` |
| `search.py`       | semantic search; `--files` prints paths to feed `aider /add` |
| `aider-local.sh`  | **Aider** → local Ornith, repo-map (`--map-tokens 8192`) + `--auto-test pytest`, semantic seed; `--planner` escalates to Claude |
| `opencode-local.sh` | **OpenCode** → local Ornith (`opencode run -m local/ornith`); config in `~/.config/opencode/opencode.json` |
| `pi-local.sh`     | **Pi** (lean MIT harness) → local model (`pi --print -ns ...`); config in `~/.pi/agent/models.json`. **`-ns`/`--no-skills` is MANDATORY** — see note |

## Which harness? (all three verified driving local Ornith, 2026-10-19)
| Harness | Speed on a trivial edit | Style | Best for |
|---|---|---|---|
| **Aider** | seconds | text search/replace diff, git-native, repo-map | tight-control pair-programming, scripted loops; `--planner` for frontier escalation |
| **Pi** | fast | lean (read/edit/bash, <1k-token prompt) | small local models where context is precious; low overhead |
| **OpenCode** | ~6 min (explores first) | heavy agent: shell + build agent + LSP/MCP | complex multi-step tasks where autonomy pays off (overkill for one-liners) |

All three need the model to serve a standard OpenAI endpoint (and the model to emit proper tool
calls — verified for Ornith and Spark). Pick per task: Aider/Pi for fast focused edits, OpenCode for autonomy.

### ⚠️ Pi gotcha (debugged 2026-10-21) — `--no-skills` is mandatory
Pi silently **auto-loads your skills into every request** — here that was **~24,000 tokens** (97% of
its prompt), which overflows small contexts and makes every turn's prefill so slow it times out
producing nothing. `-ns`/`--no-skills` drops the prompt to ~700 tokens. **`pi-local.sh` sets `-ns`.**
Even so, Pi only proved **reliable with a *fast* model** (Spark-4B wrote files instantly); with the
heavy offloaded **Ornith-35B it still times out** through Pi's agentic loop. **Net: use Pi (with
`-ns`) for fast all-GPU models; use Aider for the slow 35B** — Aider's text-diff tolerates slow
models and never hit this.


## Use
```bash
# 1. serve (both co-resident: ~7.9 GB on 8 GB — fits)
bash agent-stack/serve-embed.sh   &   # :8082
bash agent-stack/serve-ornith.sh  &   # :8080

# 2. build / refresh the code index (10s for this repo)
python agent-stack/index.py

# 3a. semantic search
python agent-stack/search.py "spreadsheet formula evaluator with cycle detection"
python agent-stack/search.py --files "self-debug loop" 6     # -> paths for aider

# 3b. agentic edit (auto-seeds relevant files, runs pytest after edits)
bash agent-stack/aider-local.sh "add CSV export to the spreadsheet engine"            # LOCAL: Ornith plans+edits
ANTHROPIC_API_KEY=sk-... bash agent-stack/aider-local.sh --planner "refactor X"        # PLANNER: Claude plans, Ornith edits
```

## Frontier escalation (`--planner`)
`--planner` uses aider's **architect/editor split**: the frontier model (Claude) does the hard
long-horizon *planning*, local Ornith applies the *edits*. You pay cloud tokens only for thinking,
not for typing — the fix for the one thing local models lose on at 200k-LOC scale (long-horizon
coherence). Needs `ANTHROPIC_API_KEY`; override the architect with `PLANNER_MODEL` (default
`sonnet`, e.g. `PLANNER_MODEL=opus`). No flag = fully local, no cloud calls.

## How it beats the context wall
Aider's **repo-map** (tree-sitter) sends a ranked *signature map of the whole repo* each turn
(not the bodies), so the model is structurally aware of all N files while only the 3–10 you're
editing are loaded in full. `search.py` adds semantic retrieval for "find code *about* X" when
names don't match. Together: 20k-LOC repos work locally; for 200k+ lean on a frontier model for
planning/hard-debug (swap `OPENAI_API_BASE`) and keep local Ornith/MiMo for the bulk edits.

## Gotchas (learned the hard way)
- **nomic-embed native ctx = 2048 tok** → keep chunks small (this indexer caps ~1500 chars). Rope-scaling past 2048 degrades quality.
- Embed server **needs `--parallel 1 -b 8192 -ub 8192`** or it splits ctx into 2048-tok slots and 500s on bigger chunks.
- Clear `LLAMA_ARG_*` before launching (turbo3 env leak) — both serve scripts do this.
- Model roles: **Ornith** = planner+coder (default); swap to **MiMo-9B** (`--reasoning-budget 8000`) for faster bulk edits, **Bonsai-2-4B** for cheap fixes.

**Config setup** (one-time): copy `opencode.example.json` → `~/.config/opencode/opencode.json` and `pi-models.example.json` → `~/.pi/agent/models.json` (both already point at local Ornith `:8080`, model id `ornith`).

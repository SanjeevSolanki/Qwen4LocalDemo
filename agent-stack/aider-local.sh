#!/bin/bash
# Aider over this repo with semantic file-seeding + repo-map + auto-test.
#
#   bash aider-local.sh "task..."              LOCAL   : Ornith plans AND edits (no cloud)
#   bash aider-local.sh --planner "task..."    PLANNER : Claude (architect) plans, local Ornith applies edits
#
# PLANNER uses aider's architect/editor split: the frontier model does the hard long-horizon
# reasoning, the local model does the mechanical diff-writing — so you pay cloud tokens only for
# thinking, not for typing. Needs ANTHROPIC_API_KEY. Override the planner with PLANNER_MODEL
# (default "sonnet"; aider resolves that alias to the current Sonnet, or set e.g. opus).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
export OPENAI_API_BASE="http://127.0.0.1:8080/v1"   # local Ornith (editor, and planner in LOCAL mode)
export OPENAI_API_KEY="dummy"

PLANNER=0
if [ "${1:-}" = "--planner" ]; then PLANNER=1; shift; fi
TASK="$*"

if [ "$PLANNER" = 1 ]; then
  : "${ANTHROPIC_API_KEY:?--planner needs ANTHROPIC_API_KEY (Claude is the architect; local Ornith stays the editor)}"
  MODEL_ARGS=(--architect --model "${PLANNER_MODEL:-sonnet}" --editor-model openai/ornith)
  echo "mode: PLANNER  architect=${PLANNER_MODEL:-sonnet} (Anthropic)  editor=openai/ornith (local :8080)"
else
  MODEL_ARGS=(--model openai/ornith)
  echo "mode: LOCAL    Ornith plans + edits (:8080), no cloud"
fi

# semantic retrieval -> seed the right files so aider starts with the relevant context
SEED=""
if [ -n "$TASK" ] && [ -f "$HERE/code_index.db" ]; then
  SEED=$(python "$HERE/search.py" --files "$TASK" 6 2>/dev/null)
  [ -n "$SEED" ] && echo "seed files: $SEED"
fi

exec aider "${MODEL_ARGS[@]}" \
  --map-tokens 8192 \
  --auto-test --test-cmd "pytest -q" \
  --no-show-model-warnings \
  $SEED ${TASK:+--message "$TASK"}

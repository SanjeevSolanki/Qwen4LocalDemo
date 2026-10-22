#!/bin/bash
# Bonsai-2-9B (PrismML ternary Qwen3.5) as an OpenAI-compatible endpoint on :8081.
# Uses the PrismML fork (NOT turboquant/mainline). Keep turbo LLAMA_ARG_* defaults from leaking in.
# --reasoning-effort medium bounds thinking for agent/fixer use; --alias bonsai maps Pi's model id here.
BIN="/c/Users/Sanjeev Solanki/prismml-llama/build/bin/Release"
M="C:/Users/Sanjeev Solanki/gemma-lab/minicpm-lab/Ternary-Bonsai-2-9B-PQ2_0.gguf"
for v in $(env | grep -oE '^LLAMA_ARG_[A-Z_]+'); do unset "$v"; done   # clear turbo3 env leak
# Default 40k context matches the verified Bonsai-2 small-family config. For snappy chat set BONSAI_CTX=8192.
exec "$BIN/llama-server.exe" -m "$M" -ngl 99 -c "${BONSAI_CTX:-40960}" -fa on \
  --jinja --reasoning on --reasoning-effort medium \
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 --repeat-last-n 64 \
  --cache-type-k q8_0 --cache-type-v f16 --port 8081 --alias bonsai
